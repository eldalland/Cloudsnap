import json
import os
import uuid
from datetime import datetime
from urllib.parse import quote, unquote_plus
import boto3
from PIL import Image
import io

s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

# CloudFront distribution for serving processed images, from terraform env for this lambda func
CLOUDFRONT_ASSET_DOMAIN = os.environ["CLOUDFRONT_ASSET_DOMAIN"]

RESIZE_CONFIGS = {
    "facebook": (1200, 630),
    "instagram": (1080, 1080),
    "linkedin": (1200, 628),
    "website": (800, 600)
}

def lambda_handler(event, context):
    print("=== TRACE 1: LAMBDA ACTIVATED SUCCESSFULLY ===")
    print("RECEIVED EVENT PAYLOAD:", json.dumps(event))
    
    processed_bucket = os.environ['PROCESSED_BUCKET']
    table_name = os.environ['DYNAMODB_TABLE']
    table = dynamodb.Table(table_name)
    
    s3_record = event['Records'][0]
    source_bucket, source_key, username, file_name = parse_s3_record(s3_record)
    
    print(f"=== TRACE 2: PARSED PATHS === Source Bucket: {source_bucket} | Key: {source_key}")
    
    try:
        print("=== TRACE 3: DOWNLOADING FROM S3 ===")
        response = s3_client.get_object(Bucket=source_bucket, Key=source_key)
        image_data = response['Body'].read()
        
        print(f"=== TRACE 4: DOWNLOAD COMPLETE === Size: {len(image_data)} bytes, User: {username}")
        
        original_image = Image.open(io.BytesIO(image_data))
        original_image.load()
        file_format = original_image.format if original_image.format else 'JPEG'
        
        resized_urls = {}
        photo_id = str(uuid.uuid4())
        
        print(f"=== TRACE 5: STARTING RESIZE LOOP FOR FORMAT: {file_format} ===")
        for platform, dimensions in RESIZE_CONFIGS.items():
            img_copy = original_image.copy()
            img_copy.thumbnail(dimensions)
            
            buffer = io.BytesIO()
            img_copy.save(buffer, format=file_format)
            buffer.seek(0)
            destination_key = f"{username}/{photo_id}/{platform}/{file_name}"
            print(f"-> Uploading {platform} variant to: {processed_bucket}/{destination_key}")
            
            s3_client.put_object(
                Bucket=processed_bucket,
                Key=destination_key,
                Body=buffer,
                ContentType=response['ContentType'],
                ContentDisposition='attachment'
            )
            # Use CloudFront URL instead of direct S3 URL
            # Re-quote URL for URL format (spaces go back to %2 e.t.c)
            resized_urls[platform] = f"{CLOUDFRONT_ASSET_DOMAIN}{quote(destination_key)}"
            
        print("=== TRACE 6: WRITING TO DYNAMODB ===")
        
        # Enforce clean formatting of the map layout
        db_payload = {
            'photo_id': str(photo_id),
            'user_id' : username,
            'OriginalFileName': str(file_name),
            'SourceS3Path': f"s3://{source_bucket}/{source_key}",
            'ProcessedTimestamp': datetime.utcnow().isoformat() + 'Z',
            'Variants': {str(k): str(v) for k, v in resized_urls.items()} # Strict string map evaluation
        }
        
        print("PAYLOAD BEING SENT TO DYNAMODB:", json.dumps(db_payload))
        
        table.put_item(Item=db_payload)
        print("=== TRACE 6b: DYNAMODB WRITE CONFIRMED ===")
        
        print("=== TRACE 7: PIPELINE COMPLETE ===")
        return {
            'statusCode': 200,
            'body': json.dumps('Image processing complete!')
        }

    except Exception as e:
        print(f"!!! CRITICAL ERROR AT KEY {source_key} !!!")
        # Check if it's a native boto3 service error with full metadata
        if hasattr(e, 'response'):
            print("AWS SERVICE ERROR DETAILS:", json.dumps(e.response, indent=2))
        else:
            print("GENERIC EXCEPTION DETAILS:", str(e))
        raise e
    
def parse_s3_record(record):
    """Return the bucket, decoded key, username and filename from an S3 event record."""
    bucket = record['s3']['bucket']['name']
    key = unquote_plus(record['s3']['object']['key'])

    parts = key.split('/')
    if len(parts) < 3 or parts[0] != 'uploads':
        raise ValueError(f"Unexpected key format: {key}")

    username = parts[1]
    file_name = parts[-1]
    return bucket, key, username, file_name
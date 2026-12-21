"""Runs before test modules are imported.

image_processor creates its boto3 clients at import time, so dummy credentials
must be set first. They also stop tests from ever using a real AWS account.
"""
import os

os.environ["AWS_ACCESS_KEY_ID"] = "testing"
os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
os.environ["AWS_SESSION_TOKEN"] = "testing"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
os.environ["CLOUDFRONT_ASSET_DOMAIN"] = "https://example.cloudfront.net/"
os.environ["DYNAMODB_TABLE_NAME"] = "test-table" 

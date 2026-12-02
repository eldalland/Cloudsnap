# Cloudsnap

A serverless photo app on AWS. Upload one image and get back versions sized for Facebook, Instagram, LinkedIn, and the web.

**[Live demo](https://dq6v2g6tyalrb.cloudfront.net/)**

![Cloudsnap home page](docs/screenshot.png)

## How it works

```mermaid
flowchart LR
    User([Browser]) -->|sign in| Cognito
    User -->|request upload URL| API[API Gateway]
    API --> Upload[Upload Lambda]
    User -->|upload with presigned URL| Uploads[(S3 uploads)]
    Uploads -->|triggers| Resize[Resize Lambda]
    Resize --> Processed[(S3 processed)]
    Resize --> DB[(DynamoDB)]
    API --> Query[Query Lambda]
    Query --> DB
    Processed --> CDN[CloudFront]
    CDN -->|download| User
```

Images are scaled to fit within these sizes, keeping their original proportions:

| Target | Maximum size |
| --- | --- |
| Facebook | 1200 × 630 |
| Instagram | 1080 × 1080 |
| LinkedIn | 1200 × 628 |
| Website | 800 × 600 |

## Tech stack

- **Backend:** Python 3.11 on AWS Lambda, with Pillow for resizing
- **Frontend:** HTML, CSS, and JavaScript, served from S3 through CloudFront
- **Auth:** Amazon Cognito, with JWT authorization on API Gateway
- **Storage:** S3 and DynamoDB
- **Monitoring:** CloudWatch alarms with SNS email alerts
- **Infrastructure:** Terraform, with remote state encrypted by KMS
- **CI/CD:** GitHub Actions, authenticating to AWS with OIDC

## Deployment

Pushing to `main` runs the [deploy workflow](.github/workflows/deploy.yaml), which applies the Terraform configuration and updates the frontend and Lambda functions.

<details>
<summary>First-time Terraform setup</summary>

Create the state bucket before the first `terraform apply`:

```bash
aws s3 mb s3://cloudsnap-terraform-state-bucket --region us-east-1

aws s3api put-bucket-versioning \
  --bucket cloudsnap-terraform-state-bucket \
  --versioning-configuration Status=Enabled

aws s3api put-public-access-block \
  --bucket cloudsnap-terraform-state-bucket \
  --public-access-block-configuration \
  "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

aws s3api put-bucket-policy \
  --bucket cloudsnap-terraform-state-bucket \
  --policy file://terraform-state-bucket-policy.json
```

Then initialize and deploy:

```bash
terraform init -backend-config=backend-config.hcl
terraform plan
terraform apply
```

</details>

See [DEPLOYMENT.md](DEPLOYMENT.md) for state management and troubleshooting.

## Team

Capstone project for NPower's Solutions Architect course, by Erik Dalland, Ametelwokil Omer, Jean Cespedes, and Howard Bryels.

- **Erik Dalland:** Lambda functions, JavaScript integration with AWS services (Cognito, API Gateway, Lambda), and CI/CD workflows
- **Ametelwokil Omer:** CSS styling and UI scripting

AI was used largely for debugging and for help with JWT and OAuth formatting.

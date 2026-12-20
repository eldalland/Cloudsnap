# CloudSnap Deployment Guide

Pushing to `main` deploys CloudSnap. The GitHub Actions workflow [`.github/workflows/deploy.yaml`](.github/workflows/deploy.yaml) ("Deploy Cloudsnap") runs the tests, applies Terraform, then publishes the frontend and Lambda code.

## Deploying

1. Push your changes to a branch and open a pull request. This does not trigger the workflow.
2. If you changed any `.tf` files, review the output of `terraform plan` (see [Running Terraform locally](#running-terraform-locally)).
3. Merge into `main`. The merge starts the deployment.
4. Follow the run in the repository's **Actions** tab.

> **Note:** The workflow runs `terraform apply -auto-approve`, so infrastructure changes go live without a manual approval step. The workflow runs tests before applying Terraform, and a failing test stops the deployment. The tests only run after you merge, so run `python -m pytest` locally first.

There is no manual trigger. To repeat a deployment, re-run a previous run from the **Actions** tab. A commit message containing `[skip ci]` skips the deployment.

## What the workflow does

1. Runs the tests in `backend/tests/`.
2. Signs in to AWS using OIDC.
3. Builds a zip for each Lambda function. The image processor zip includes a Linux build of Pillow for Python 3.11.
4. Runs `terraform init`, `validate`, `plan` and `apply`.
5. Syncs `frontend/` to the `cloudsnap-staticsite` bucket. Files that are no longer in `frontend/` are deleted from the bucket.
6. Uploads the new code to the three Lambda functions.

Terraform creates the Lambda functions with placeholder code (`backend/placeholder.zip`). Step 6 replaces it with the real code.

Only one deployment runs at a time. If you push to `main` during a deployment, the new one waits for it to finish. Only the newest waiting deployment is kept, and it includes the earlier commits.

The workflow does not clear the CloudFront cache, so frontend changes can take a few minutes to appear.

## Project files

| File | Purpose |
| --- | --- |
| `.github/workflows/deploy.yaml` | Deployment workflow |
| `main.tf` | State backend, AWS resources and outputs |
| `kms.tf` | KMS key variables and lookups |
| `backend-config.hcl` | Optional backend settings for local use |
| `github-actions-policy.json` | Reference copy of the GitHub Actions role permissions; not applied by Terraform |
| `backend/image_upload.py` | Upload handler |
| `backend/image_processor.py` | Image resizing |
| `backend/db_metadata_query.py` | Image metadata queries |
| `frontend/` | Static website |

## AWS resources

All resources are in `us-east-1`.

**Lambda functions**

| Function | Source file | Triggered by |
| --- | --- | --- |
| `serverless-photo-app-lambda` | `image_upload.py` | `POST /get-presigned-url`, `POST /upload` |
| `cloudsnap-image-processor-lambda` | `image_processor.py` | New objects under `uploads/` in `cloudsnap-uploaded` |
| `sharing_photos_group6` | `db_metadata_query.py` | `GET /get-processed-images` |

**S3 buckets**

| Bucket | Contents |
| --- | --- |
| `cloudsnap-uploaded` | Original uploads |
| `cloudsnap-resized` | Resized images |
| `cloudsnap-staticsite` | Frontend |
| `cloudsnap-terraform-state-bucket` | Terraform state and its lock file |

**DynamoDB table**

| Table | Contents |
| --- | --- |
| `cloudsnap-image-metadata` | Image metadata |

**Other services**

- **API Gateway:** `cloudsnap-api`, with Cognito JWT authorization on every route
- **Cognito:** `cloudsnap-user-pool` and `cloudsnap_identity_pool`
- **CloudFront:** one distribution for the site and one for processed images
- **Monitoring:** the `cloudsnap-api-request-flood` alarm, which sends email through the `cloudsnap-api-alerts` SNS topic

## AWS access

The workflow assumes the role `arn:aws:iam::026344354643:role/github-actions` through OIDC, so no AWS keys are stored in GitHub. Terraform does not manage this role or the KMS key `alias/cloudsnap-terraform`. Both must exist before a deployment can succeed.

## Terraform state

State is stored at `s3://cloudsnap-terraform-state-bucket/prod/terraform.tfstate`, encrypted with KMS. Never commit `.tfstate` files to Git.

### State locking

Locking stops two Terraform runs from changing the state at the same time. It is turned on by `use_lockfile = true` in the `main.tf` backend block, so it covers both the workflow and local runs. It requires Terraform 1.10 or newer.

While Terraform runs, it keeps a lock file next to the state at `prod/terraform.tfstate.tflock`, and deletes it when it finishes. A second run that starts in the meantime stops with a lock error.

Deployments wait for each other, so they should not hit this error. It can still happen when a local run overlaps with a deployment. Wait for the first run to finish, then re-run the one that failed.

This lock only protects Terraform state. It is unrelated to the `cloudsnap-image-metadata` table or to user uploads.

## Running Terraform locally

You need Terraform and AWS credentials with access to the project. Use local runs mainly to review changes before merging:

```bash
terraform init -backend-config=backend-config.hcl
terraform validate
terraform plan
```

If Terraform reports that the backend configuration changed, add `-reconfigure` to the `init` command.

## Troubleshooting

### The workflow did not start

Check that the commit reached `main` and that its message does not contain `[skip ci]`.

### State is locked

Another run may be in progress, so check the **Actions** tab and ask anyone who runs Terraform locally. If nothing is running, an interrupted run left its lock behind. Remove it using the lock ID from the error message:

```bash
terraform force-unlock LOCK_ID
```

### A Lambda function returns an error or placeholder response

Check that the "Update ... Lambda" steps succeeded in the workflow run, then read the function's logs:

```bash
aws logs tail /aws/lambda/cloudsnap-image-processor-lambda --since 1h --region us-east-1
```

## After deploying

1. Open the [live site](https://dq6v2g6tyalrb.cloudfront.net/) and sign in.
2. Upload an image and check that all four sizes appear and download.
3. If something fails, check the Lambda logs in CloudWatch.

If Cognito, API Gateway or CloudFront is ever recreated, its IDs and URLs change. Update the hardcoded values in `frontend/script.js`, `backend/image_processor.py`, `backend/db_metadata_query.py` and the upload bucket's CORS rule in `main.tf`.

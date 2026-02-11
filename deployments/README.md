# Payment API POC - Deployment Guide

## Overview

This directory contains the AWS CDK infrastructure code for the Payment API POC. The infrastructure is defined in Python and follows strict separation between infrastructure (CDK) and business logic (Lambda).

## Architecture

The stack deploys:
- **DynamoDB Table**: Stores payment transactions with GSI for date-based queries
- **SQS Queue**: Decouples API ingestion from processing (with DLQ)
- **SNS Topic**: Publishes payment notifications
- **S3 Bucket**: Stores daily EOD CSV files
- **API Gateway**: REST API with POST /payments endpoint
- **Lambda Functions**:
  - Ingestion Lambda: Receives and queues payment requests
  - Processing Lambda: Validates, stores, and notifies
- **Glue Job**: Generates daily EOD files
- **EventBridge Schedule**: Triggers Glue job daily at 1:00 AM UTC

## Prerequisites

1. **AWS CLI** configured with appropriate credentials
2. **AWS CDK** installed: `npm install -g aws-cdk`
3. **Python 3.13** or compatible version
4. **CDK Dependencies**: `pip install -r requirements-cdk.txt`

## Deployment Steps

### 1. Install CDK Dependencies

```bash
pip install -r requirements-cdk.txt
```

### 2. Configure AWS Credentials

Ensure your AWS CLI is configured for ap-south-1 (Mumbai) region:

```bash
aws configure
# AWS Access Key ID: [your-access-key]
# AWS Secret Access Key: [your-secret-key]
# Default region name: ap-south-1
# Default output format: json
```

Or set environment variables:

```bash
export AWS_DEFAULT_REGION=ap-south-1
export AWS_REGION=ap-south-1
```

### 3. Bootstrap CDK (First Time Only)

Bootstrap CDK in ap-south-1 region:

```bash
cdk bootstrap aws://ACCOUNT-ID/ap-south-1
```

Replace `ACCOUNT-ID` with your AWS account ID (find it with `aws sts get-caller-identity`).

### 4. Synthesize CloudFormation Template

```bash
cdk synth
```

This validates the CDK code and generates the CloudFormation template.

### 5. Deploy the Stack

```bash
cdk deploy --region ap-south-1
```

Or if you want to specify the region in the command:

```bash
cdk deploy -c region=ap-south-1
```

Review the changes and confirm deployment when prompted (type 'y').

### 5. Upload Glue Script

After deployment, upload the Glue script to the S3 bucket:

```bash
aws s3 cp glue/eod_generator.py s3://dev-payment-glue-scripts-ACCOUNT-ID/eod_generator.py
aws s3 cp glue/models.py s3://dev-payment-glue-scripts-ACCOUNT-ID/models.py
```

### 6. Configure SNS Email Subscription (Optional)

To receive email notifications:

```bash
aws sns subscribe \
  --topic-arn arn:aws:sns:REGION:ACCOUNT-ID:dev-payment-notifications \
  --protocol email \
  --notification-endpoint your-email@example.com
```

Confirm the subscription via the email you receive.

## Stack Outputs

After deployment, the stack outputs:
- **ApiUrl**: Base URL for the API Gateway
- **ApiEndpoint**: Full POST /payments endpoint URL
- **TransactionTableName**: DynamoDB table name
- **PaymentQueueUrl**: SQS queue URL
- **NotificationTopicArn**: SNS topic ARN
- **EODBucketName**: S3 bucket for EOD files
- **GlueJobName**: Glue job name

## Testing the Deployment

### 1. Submit a Payment Request

```bash
curl -X POST https://YOUR-API-ID.execute-api.REGION.amazonaws.com/v1/payments \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 100.50,
    "currency": "USD",
    "customer_email": "test@example.com",
    "description": "Test payment"
  }'
```

Expected response (HTTP 202):
```json
{
  "transaction_id": "uuid-here",
  "status": "QUEUED",
  "message": "Payment request accepted for processing"
}
```

### 2. Verify Transaction in DynamoDB

```bash
aws dynamodb scan --table-name dev-payments-transactions
```

### 3. Manually Trigger EOD Job

```bash
aws glue start-job-run \
  --job-name dev-payment-eod-generator \
  --arguments '{"--date":"2024-01-15"}'
```

### 4. Check EOD File in S3

```bash
aws s3 ls s3://dev-payment-eod-files-ACCOUNT-ID/eod-files/
aws s3 cp s3://dev-payment-eod-files-ACCOUNT-ID/eod-files/eod-2024-01-15.csv -
```

## Resource Naming Convention

All resources follow the pattern: `{environment}-{service}-{resource}`

Example:
- Table: `dev-payments-transactions`
- Queue: `dev-payment-queue`
- Lambda: `dev-payment-ingestion`

## Security Considerations

### Least Privilege IAM

All IAM roles follow the principle of least privilege:
- Ingestion Lambda: Only SQS send permissions
- Processing Lambda: Only DynamoDB write and SNS publish
- Glue Job: Only DynamoDB read and S3 write

### API Authentication

**NOTE**: This POC does not implement authentication. For production:
1. Add API Gateway authorizer (Lambda or Cognito)
2. Implement request signing
3. Add rate limiting per client

### Data Protection

- No sensitive data is logged to CloudWatch
- DynamoDB encryption at rest (default)
- S3 bucket encryption (default)

## Monitoring

### CloudWatch Logs

- Ingestion Lambda: `/aws/lambda/dev-payment-ingestion`
- Processing Lambda: `/aws/lambda/dev-payment-processing`
- Glue Job: `/aws-glue/jobs/dev-payment-eod-generator`

### CloudWatch Metrics

Monitor:
- API Gateway: Request count, latency, 4xx/5xx errors
- SQS: Messages sent, messages received, queue depth
- Lambda: Invocations, errors, duration, throttles
- DynamoDB: Read/write capacity, throttles

### Alarms (Recommended)

Create CloudWatch alarms for:
- API Gateway 5xx error rate > 1%
- SQS DLQ message count > 0
- Lambda error rate > 5%
- Glue job failures

## Cleanup

To destroy all resources:

```bash
cdk destroy
```

**WARNING**: This will delete all data including DynamoDB tables and S3 buckets.

## Troubleshooting

### Lambda Import Errors

If Lambda functions fail with import errors, ensure:
1. All dependencies are in the Lambda deployment package
2. The handler path matches the function name
3. Python version matches runtime (3.13)

### Glue Job Failures

If Glue job fails:
1. Check CloudWatch logs: `/aws-glue/jobs/dev-payment-eod-generator`
2. Verify script is uploaded to S3
3. Verify IAM role has DynamoDB read and S3 write permissions
4. Check environment variables are set correctly

### SQS Messages Not Processing

If messages remain in queue:
1. Check Processing Lambda CloudWatch logs
2. Verify Lambda has DynamoDB and SNS permissions
3. Check DLQ for failed messages
4. Verify environment variables are set

## Cost Estimation

For POC usage (low volume):
- DynamoDB: Pay-per-request, ~$0.25 per million requests
- Lambda: Free tier covers most POC usage
- API Gateway: ~$3.50 per million requests
- S3: Minimal storage costs
- Glue: ~$0.44 per DPU-hour (runs once daily)

**Estimated monthly cost**: < $10 for POC usage

## Next Steps

For production deployment:
1. Add API authentication (Cognito or Lambda authorizer)
2. Implement request validation at API Gateway level
3. Add CloudWatch alarms and dashboards
4. Enable X-Ray tracing for distributed tracing
5. Implement backup strategy for DynamoDB
6. Add WAF rules for API Gateway
7. Implement multi-region deployment
8. Add CI/CD pipeline for automated deployments

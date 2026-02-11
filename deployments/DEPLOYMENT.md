# Payment API POC - Complete Deployment Guide for ap-south-1

## Quick Start Deployment

This guide will walk you through deploying the Payment API POC to AWS ap-south-1 (Mumbai) region.

## Prerequisites

1. **AWS Account** with appropriate permissions
2. **AWS CLI** installed and configured
3. **Node.js** (for CDK CLI): `node --version` (v14 or later)
4. **Python 3.13** or compatible: `python --version`
5. **AWS CDK CLI**: `npm install -g aws-cdk`

## Step-by-Step Deployment

### Step 1: Verify Prerequisites

```bash
# Check AWS CLI
aws --version

# Check your AWS account and region
aws sts get-caller-identity
aws configure get region

# Check Node.js (for CDK)
node --version

# Check Python
python --version

# Check CDK
cdk --version
```

### Step 2: Configure AWS for ap-south-1

```bash
# Set region to ap-south-1 (Mumbai)
aws configure set region ap-south-1

# Verify configuration
aws configure get region
# Should output: ap-south-1
```

### Step 3: Install Python Dependencies

```bash
# Install CDK dependencies
pip install -r requirements-cdk.txt

# Install Lambda dependencies (for local testing)
pip install -r requirements.txt
```

### Step 4: Bootstrap CDK (First Time Only)

```bash
# Get your AWS account ID
export AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

# Bootstrap CDK in ap-south-1
cdk bootstrap aws://${AWS_ACCOUNT_ID}/ap-south-1
```

Expected output:
```
✅  Environment aws://123456789012/ap-south-1 bootstrapped
```

### Step 5: Synthesize and Validate

```bash
# Generate CloudFormation template
cdk synth

# This will output the CloudFormation template
# Check for any errors in the output
```

### Step 6: Deploy the Stack

```bash
# Deploy to ap-south-1
cdk deploy --region ap-south-1

# Or use context variable
cdk deploy -c region=ap-south-1
```

You'll see a summary of resources to be created. Type **y** to confirm.

Expected resources:
- 1 DynamoDB table
- 1 SQS queue + 1 DLQ
- 1 SNS topic
- 2 S3 buckets (EOD files + Glue scripts)
- 1 API Gateway
- 2 Lambda functions
- 1 Glue job
- 1 EventBridge rule
- Multiple IAM roles and policies
- CloudWatch log groups

Deployment takes approximately **5-10 minutes**.

### Step 7: Upload Glue Scripts

After deployment completes, upload the Glue scripts:

```bash
# Get the Glue scripts bucket name from stack outputs
export GLUE_BUCKET=$(aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs[?OutputKey==`GlueScriptsBucketName`].OutputValue' \
  --output text \
  --region ap-south-1)

# Upload Glue scripts
aws s3 cp glue/eod_generator.py s3://${GLUE_BUCKET}/eod_generator.py --region ap-south-1
aws s3 cp glue/models.py s3://${GLUE_BUCKET}/models.py --region ap-south-1
aws s3 cp lambda/shared/logging_helper.py s3://${GLUE_BUCKET}/logging_helper.py --region ap-south-1
aws s3 cp lambda/shared/retry_helper.py s3://${GLUE_BUCKET}/retry_helper.py --region ap-south-1

echo "✅ Glue scripts uploaded successfully"
```

### Step 8: Get Stack Outputs

```bash
# Get all stack outputs
aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs' \
  --region ap-south-1

# Or get specific outputs
export API_URL=$(aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiUrl`].OutputValue' \
  --output text \
  --region ap-south-1)

echo "API URL: ${API_URL}"
```

## Testing the Deployment

### Test 1: Submit a Payment Request

```bash
# Submit a test payment
curl -X POST ${API_URL}/payments \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 100.50,
    "currency": "INR",
    "customer_email": "test@example.com",
    "description": "Test payment from Mumbai"
  }'
```

Expected response (HTTP 202):
```json
{
  "transaction_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "QUEUED",
  "message": "Payment request accepted for processing"
}
```

### Test 2: Verify Transaction in DynamoDB

```bash
# Get table name
export TABLE_NAME=$(aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs[?OutputKey==`TransactionTableName`].OutputValue' \
  --output text \
  --region ap-south-1)

# Scan table
aws dynamodb scan \
  --table-name ${TABLE_NAME} \
  --region ap-south-1 \
  --max-items 5
```

### Test 3: Check Lambda Logs

```bash
# Ingestion Lambda logs
aws logs tail /aws/lambda/dev-payment-ingestion \
  --follow \
  --region ap-south-1

# Processing Lambda logs
aws logs tail /aws/lambda/dev-payment-processing \
  --follow \
  --region ap-south-1
```

### Test 4: Manually Trigger EOD Job

```bash
# Get Glue job name
export GLUE_JOB=$(aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs[?OutputKey==`GlueJobName`].OutputValue' \
  --output text \
  --region ap-south-1)

# Trigger job for today's date
export TODAY=$(date +%Y-%m-%d)
aws glue start-job-run \
  --job-name ${GLUE_JOB} \
  --arguments "{\"--date\":\"${TODAY}\"}" \
  --region ap-south-1
```

### Test 5: Check EOD File in S3

```bash
# Get EOD bucket name
export EOD_BUCKET=$(aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs[?OutputKey==`EODBucketName`].OutputValue' \
  --output text \
  --region ap-south-1)

# List EOD files
aws s3 ls s3://${EOD_BUCKET}/eod-files/ --region ap-south-1

# Download today's EOD file
aws s3 cp s3://${EOD_BUCKET}/eod-files/eod-${TODAY}.csv - --region ap-south-1
```

## Optional: Configure Email Notifications

```bash
# Get SNS topic ARN
export TOPIC_ARN=$(aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs[?OutputKey==`NotificationTopicArn`].OutputValue' \
  --output text \
  --region ap-south-1)

# Subscribe your email
aws sns subscribe \
  --topic-arn ${TOPIC_ARN} \
  --protocol email \
  --notification-endpoint your-email@example.com \
  --region ap-south-1

# Check your email and confirm the subscription
```

## Monitoring

### CloudWatch Dashboard

```bash
# Open CloudWatch console for ap-south-1
echo "https://ap-south-1.console.aws.amazon.com/cloudwatch/home?region=ap-south-1"
```

### View Metrics

- **API Gateway**: Request count, latency, errors
- **Lambda**: Invocations, duration, errors, throttles
- **SQS**: Messages sent/received, queue depth
- **DynamoDB**: Read/write capacity, throttles

### View Logs

```bash
# List all log groups
aws logs describe-log-groups \
  --log-group-name-prefix /aws/lambda/dev-payment \
  --region ap-south-1

# Tail ingestion logs
aws logs tail /aws/lambda/dev-payment-ingestion --follow --region ap-south-1

# Tail processing logs
aws logs tail /aws/lambda/dev-payment-processing --follow --region ap-south-1

# Tail Glue job logs
aws logs tail /aws-glue/jobs/dev-payment-eod-generator --follow --region ap-south-1
```

## Troubleshooting

### Issue: CDK Bootstrap Failed

```bash
# Ensure you have the correct permissions
aws iam get-user

# Try bootstrapping with explicit credentials
cdk bootstrap aws://ACCOUNT-ID/ap-south-1 \
  --profile your-profile-name
```

### Issue: Lambda Import Errors

Check Lambda logs:
```bash
aws logs tail /aws/lambda/dev-payment-ingestion --region ap-south-1
```

Common fixes:
- Ensure Python version matches (3.13)
- Check handler path in CDK stack
- Verify all dependencies are included

### Issue: Glue Job Fails

```bash
# Check Glue job logs
aws logs tail /aws-glue/jobs/dev-payment-eod-generator --region ap-south-1

# Verify scripts are uploaded
aws s3 ls s3://${GLUE_BUCKET}/ --region ap-south-1

# Check Glue job configuration
aws glue get-job --job-name ${GLUE_JOB} --region ap-south-1
```

### Issue: No Transactions in DynamoDB

1. Check if API request succeeded (HTTP 202)
2. Check SQS queue for messages
3. Check Processing Lambda logs for errors
4. Verify IAM permissions

```bash
# Check SQS queue
export QUEUE_URL=$(aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs[?OutputKey==`PaymentQueueUrl`].OutputValue' \
  --output text \
  --region ap-south-1)

aws sqs get-queue-attributes \
  --queue-url ${QUEUE_URL} \
  --attribute-names All \
  --region ap-south-1
```

## Cost Estimation for ap-south-1

Approximate costs for POC usage (low volume):

- **DynamoDB**: On-demand pricing, ~₹2 per million requests
- **Lambda**: Free tier covers 1M requests/month
- **API Gateway**: ~₹280 per million requests
- **S3**: Minimal storage costs (~₹2/GB/month)
- **Glue**: ~₹35 per DPU-hour (runs once daily, ~5 min)
- **Data Transfer**: Within region is free

**Estimated monthly cost**: < ₹800 for POC usage

## Cleanup

To remove all resources:

```bash
# Delete the stack
cdk destroy --region ap-south-1

# Confirm deletion when prompted
```

**⚠️ WARNING**: This will permanently delete:
- All DynamoDB data
- All S3 files (EOD files and Glue scripts)
- All CloudWatch logs
- All infrastructure

## Next Steps

1. ✅ Test the API with various payment scenarios
2. ✅ Monitor CloudWatch metrics and logs
3. ✅ Set up CloudWatch alarms for errors
4. ✅ Configure email notifications via SNS
5. ✅ Review IAM permissions and security
6. ⬜ Add API authentication (Cognito/Lambda authorizer)
7. ⬜ Implement CI/CD pipeline
8. ⬜ Add comprehensive monitoring dashboard

## Support

For issues or questions:
1. Check CloudWatch logs for error details
2. Review the troubleshooting section above
3. Verify all prerequisites are met
4. Ensure AWS credentials have sufficient permissions

## Region-Specific Notes for ap-south-1

- **Latency**: Optimized for users in India and South Asia
- **Compliance**: Data residency in India
- **Availability Zones**: 3 AZs available
- **Services**: All required services (Lambda, DynamoDB, Glue, etc.) are available
- **Pricing**: Slightly different from us-east-1, but similar overall costs

---

**Deployment Status**: Ready for ap-south-1 (Mumbai) region ✅

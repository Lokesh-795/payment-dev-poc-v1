#!/bin/bash
# Deployment script for Payment API POC

set -e

echo "🚀 Starting Payment API POC Deployment to ap-south-1..."

# Check prerequisites
echo "✓ Checking prerequisites..."
command -v aws >/dev/null 2>&1 || { echo "❌ AWS CLI is required but not installed."; exit 1; }
command -v cdk >/dev/null 2>&1 || { echo "❌ AWS CDK is required but not installed."; exit 1; }
command -v python >/dev/null 2>&1 || { echo "❌ Python is required but not installed."; exit 1; }

# Get AWS account ID
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
echo "✓ AWS Account: $AWS_ACCOUNT_ID"

# Check region
AWS_REGION=$(aws configure get region)
if [ "$AWS_REGION" != "ap-south-1" ]; then
    echo "⚠️  Current region is $AWS_REGION, setting to ap-south-1..."
    aws configure set region ap-south-1
fi
echo "✓ Region: ap-south-1"

# Install dependencies
echo "📦 Installing CDK dependencies..."
pip install -r requirements.txt -q

# Bootstrap CDK (if needed)
echo "🔧 Bootstrapping CDK..."
cdk bootstrap aws://$AWS_ACCOUNT_ID/ap-south-1 --require-approval never

# Synthesize
echo "🔨 Synthesizing CloudFormation template..."
cdk synth

# Deploy
echo "🚀 Deploying stack..."
cdk deploy --require-approval never

# Upload Glue scripts
echo "📤 Uploading Glue scripts to S3..."
GLUE_BUCKET=$(aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs[?OutputKey==`GlueScriptsBucketName`].OutputValue' \
  --output text \
  --region ap-south-1)

aws s3 cp ../glue/eod_generator.py s3://$GLUE_BUCKET/eod_generator.py --region ap-south-1
aws s3 cp ../glue/models.py s3://$GLUE_BUCKET/models.py --region ap-south-1
aws s3 cp ../lambda/shared/logging_helper.py s3://$GLUE_BUCKET/logging_helper.py --region ap-south-1
aws s3 cp ../lambda/shared/retry_helper.py s3://$GLUE_BUCKET/retry_helper.py --region ap-south-1

echo "✅ Deployment complete!"
echo ""
echo "📋 Stack Outputs:"
aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs' \
  --region ap-south-1

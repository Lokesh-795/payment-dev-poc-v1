# PowerShell deployment script for Payment API POC

Write-Host "🚀 Starting Payment API POC Deployment to ap-south-1..." -ForegroundColor Green

# Check prerequisites
Write-Host "✓ Checking prerequisites..." -ForegroundColor Cyan
if (-not (Get-Command aws -ErrorAction SilentlyContinue)) {
    Write-Host "❌ AWS CLI is required but not installed." -ForegroundColor Red
    exit 1
}
if (-not (Get-Command cdk -ErrorAction SilentlyContinue)) {
    Write-Host "❌ AWS CDK is required but not installed." -ForegroundColor Red
    exit 1
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "❌ Python is required but not installed." -ForegroundColor Red
    exit 1
}

# Get AWS account ID
$AWS_ACCOUNT_ID = aws sts get-caller-identity --query Account --output text
Write-Host "✓ AWS Account: $AWS_ACCOUNT_ID" -ForegroundColor Cyan

# Check region
$AWS_REGION = aws configure get region
if ($AWS_REGION -ne "ap-south-1") {
    Write-Host "⚠️  Current region is $AWS_REGION, setting to ap-south-1..." -ForegroundColor Yellow
    aws configure set region ap-south-1
}
Write-Host "✓ Region: ap-south-1" -ForegroundColor Cyan

# Install dependencies
Write-Host "📦 Installing CDK dependencies..." -ForegroundColor Cyan
pip install -r requirements.txt -q

# Bootstrap CDK (if needed)
Write-Host "🔧 Bootstrapping CDK..." -ForegroundColor Cyan
cdk bootstrap aws://$AWS_ACCOUNT_ID/ap-south-1 --require-approval never

# Synthesize
Write-Host "🔨 Synthesizing CloudFormation template..." -ForegroundColor Cyan
cdk synth

# Deploy
Write-Host "🚀 Deploying stack..." -ForegroundColor Cyan
cdk deploy --require-approval never

# Upload Glue scripts
Write-Host "📤 Uploading Glue scripts to S3..." -ForegroundColor Cyan
$GLUE_BUCKET = aws cloudformation describe-stacks `
  --stack-name PaymentPocStack `
  --query 'Stacks[0].Outputs[?OutputKey==`GlueScriptsBucketName`].OutputValue' `
  --output text `
  --region ap-south-1

aws s3 cp ../glue/eod_generator.py s3://$GLUE_BUCKET/eod_generator.py --region ap-south-1
aws s3 cp ../glue/models.py s3://$GLUE_BUCKET/models.py --region ap-south-1
aws s3 cp ../lambda/shared/logging_helper.py s3://$GLUE_BUCKET/logging_helper.py --region ap-south-1
aws s3 cp ../lambda/shared/retry_helper.py s3://$GLUE_BUCKET/retry_helper.py --region ap-south-1

Write-Host "✅ Deployment complete!" -ForegroundColor Green
Write-Host ""
Write-Host "📋 Stack Outputs:" -ForegroundColor Cyan
aws cloudformation describe-stacks `
  --stack-name PaymentPocStack `
  --query 'Stacks[0].Outputs' `
  --region ap-south-1

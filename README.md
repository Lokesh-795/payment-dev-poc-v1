# Payment API POC

Serverless payment processing system built with AWS CDK, Lambda, DynamoDB, and Glue, deployed to ap-south-1 (Mumbai).

## Architecture Overview

```
Client → API Gateway → Ingestion Lambda → SQS Queue → Processing Lambda → DynamoDB
                                                              ↓
                                                         SNS Topic → Email
                                                              
EventBridge Schedule → Glue Job → Query DynamoDB → Generate CSV → S3
```

## Features

- **REST API**: POST /payments endpoint for payment submission
- **Asynchronous Processing**: SQS-based decoupling for scalability
- **Transaction Storage**: DynamoDB with date-based GSI for efficient queries
- **Email Notifications**: SNS-based notification system
- **Daily EOD Files**: Automated CSV generation via AWS Glue
- **Comprehensive Logging**: CloudWatch Logs with structured JSON logging
- **Error Handling**: Retry logic with exponential backoff and DLQ

## Project Structure

```
.
├── deployments/                # CDK infrastructure code
│   ├── app.py                 # CDK app entry point
│   ├── cdk.json               # CDK configuration
│   ├── payment_poc_stack.py   # Stack definition
│   ├── requirements.txt       # CDK dependencies
│   ├── deploy.sh              # Bash deployment script
│   ├── deploy.ps1             # PowerShell deployment script
│   ├── DEPLOYMENT.md          # Deployment guide
│   ├── COST_BREAKDOWN.md      # Cost analysis
│   └── README.md              # Deployment instructions
│
├── lambda/                    # Lambda function code
│   ├── payments/
│   │   ├── ingestion/        # API ingestion handler
│   │   ├── processing/       # SQS processing handler
│   │   └── models.py         # Data models
│   ├── shared/               # Shared utilities
│   │   ├── env_validator.py  # Environment validation
│   │   ├── error_response.py # Error formatting
│   │   ├── logging_helper.py # Structured logging
│   │   └── retry_helper.py   # Retry logic
│   └── requirements.txt      # Lambda dependencies
│
├── glue/                     # Glue job scripts
│   ├── eod_generator.py      # EOD file generator
│   └── models.py             # EOD data models
│
├── tests/                    # Test suites
│   ├── unit/                 # Unit tests (106 tests)
│   └── property/             # Property-based tests
│
├── requirements/             # Project requirements
└── .kiro/                    # Kiro specs and config
    ├── specs/                # Feature specifications
    └── steering/             # Engineering guidelines
```

## Architectural Boundaries

This project follows strict separation of concerns:

- **lambda/**: Pure business logic, no CDK imports
- **deployments/**: Infrastructure only, no business logic
- **glue/**: ETL scripts, independent of Lambda code
- **tests/**: Test code targeting lambda/ and glue/

**Rule**: `deployments/` may reference `lambda/`, but `lambda/` must NEVER reference `deployments/`

## Quick Start

### Prerequisites

- AWS CLI configured with credentials
- AWS CDK CLI (`npm install -g aws-cdk`)
- Python 3.13+
- Node.js 14+

### Deployment

#### Option 1: Using Deployment Scripts

**Windows (PowerShell):**
```powershell
cd deployments
.\deploy.ps1
```

**Linux/Mac (Bash):**
```bash
cd deployments
chmod +x deploy.sh
./deploy.sh
```

#### Option 2: Manual Deployment

```bash
# Navigate to deployments folder
cd deployments

# Install dependencies
pip install -r requirements.txt

# Bootstrap CDK (first time only)
cdk bootstrap aws://ACCOUNT-ID/ap-south-1

# Deploy
cdk deploy --require-approval never

# Upload Glue scripts
GLUE_BUCKET=$(aws cloudformation describe-stacks \
  --stack-name PaymentPocStack \
  --query 'Stacks[0].Outputs[?OutputKey==`GlueScriptsBucketName`].OutputValue' \
  --output text \
  --region ap-south-1)

aws s3 cp ../glue/eod_generator.py s3://$GLUE_BUCKET/eod_generator.py --region ap-south-1
aws s3 cp ../glue/models.py s3://$GLUE_BUCKET/models.py --region ap-south-1
aws s3 cp ../lambda/shared/logging_helper.py s3://$GLUE_BUCKET/logging_helper.py --region ap-south-1
aws s3 cp ../lambda/shared/retry_helper.py s3://$GLUE_BUCKET/retry_helper.py --region ap-south-1
```

## API Usage

### Submit Payment Request

**Endpoint**: `POST /payments`

**Request**:
```json
{
  "amount": 100.50,
  "currency": "INR",
  "customer_email": "customer@example.com",
  "description": "Payment for order #12345",
  "metadata": {
    "order_id": "12345",
    "source": "web"
  }
}
```

**Response** (HTTP 202):
```json
{
  "transaction_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "QUEUED",
  "message": "Payment request accepted for processing"
}
```

**Error Response** (HTTP 400):
```json
{
  "code": "INVALID_REQUEST",
  "message": "Validation failed",
  "details": {
    "field": "amount",
    "error": "Amount must be greater than zero"
  }
}
```

## Manual Operations

### Run EOD Job

```bash
# For today's date
aws glue start-job-run \
  --job-name dev-payment-eod-generator \
  --arguments '{"--date":"2026-02-11"}' \
  --region ap-south-1

# For yesterday (default)
aws glue start-job-run \
  --job-name dev-payment-eod-generator \
  --region ap-south-1
```

### Download EOD File

```bash
aws s3 cp s3://EOD-BUCKET/eod-files/eod-2026-02-11.csv . --region ap-south-1
```

## Testing

### Run All Tests

```bash
pytest tests/unit/ -v
```

### Run Specific Test File

```bash
pytest tests/unit/test_ingestion_handler.py -v
```

### Test Coverage

- **106 unit tests** covering all Lambda functions and utilities
- Tests use `moto` for AWS service mocking
- All tests pass with 100% success rate

## Data Models

### PaymentRequest

```python
{
  "amount": Decimal,           # Required, > 0
  "currency": str,             # Required, 3-letter ISO 4217
  "customer_email": str,       # Required, valid email
  "description": str,          # Optional, max 500 chars
  "metadata": dict             # Optional, key-value pairs
}
```

### Transaction

```python
{
  "transaction_id": str,       # UUID
  "timestamp": str,            # ISO 8601
  "amount": Decimal,
  "currency": str,
  "customer_email": str,
  "status": str,               # COMPLETED, FAILED
  "processing_timestamp": str,
  "date": str,                 # YYYY-MM-DD
  "description": str,          # Optional
  "metadata": dict             # Optional
}
```

### EOD File Format

CSV with headers:
```csv
transaction_id,timestamp,amount,currency,customer_email,description,status
550e8400-...,2024-01-15T10:30:00Z,100.50,INR,customer@example.com,Payment,COMPLETED
```

## Cost Estimate

- **POC/Testing**: ~₹3/month (~$0.04)
- **Light Production**: ~₹11/month (~$0.14)
- **Medium Production**: ~₹100/month (~$1.25)
- **High Production**: ~₹960/month (~$12)

See [deployments/COST_BREAKDOWN.md](deployments/COST_BREAKDOWN.md) for detailed analysis.

## Documentation

- [Deployment Guide](deployments/DEPLOYMENT.md) - Complete deployment instructions
- [Cost Breakdown](deployments/COST_BREAKDOWN.md) - Detailed cost analysis
- [Deployment README](deployments/README.md) - CDK deployment guide
- [Spec](.kiro/specs/payment-api-poc/) - Feature specifications

## Region

Deployed to: **ap-south-1 (Mumbai)**

## Cleanup

```bash
cd deployments
cdk destroy --region ap-south-1
```

⚠️ This will permanently delete all data and infrastructure.

## Security

### Current Implementation (POC)
- ✅ Least privilege IAM roles
- ✅ No hardcoded secrets
- ✅ Input validation
- ✅ No sensitive data in logs
- ❌ No API authentication (public endpoint)

### Production Recommendations
- Add API Gateway authorizer (Cognito or Lambda)
- Implement request signing
- Add rate limiting per client
- Enable AWS WAF
- Add VPC endpoints for private communication

## Contributing

This project follows strict architectural principles:
1. Architecture over convenience
2. Explicit over implicit
3. Safety over speed
4. Localized change over global refactor
5. Determinism over creativity

See `.kiro/steering/` for detailed engineering guidelines.

## License

Internal POC Project

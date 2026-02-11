# Design Document: Payment API POC

## Overview

This design implements a serverless payment processing system on AWS that demonstrates end-to-end payment workflow from API ingestion through daily reconciliation. The architecture follows strict separation between infrastructure (CDK) and business logic (Lambda), with all components communicating through managed AWS services.

The system consists of five main components:
1. **API Gateway + Ingestion Lambda**: Receives payment requests and queues them
2. **SQS Queue**: Decouples ingestion from processing
3. **Processing Lambda**: Validates, stores, and notifies
4. **DynamoDB**: Persistent transaction storage
5. **Glue Job**: Daily EOD file generation to S3

All components follow the principle of fail-fast validation, explicit error handling, and comprehensive logging.

## Architecture

### High-Level Flow

```mermaid
graph LR
    Client[Client] -->|POST /payments| APIGW[API Gateway]
    APIGW --> IngestLambda[Ingestion Lambda]
    IngestLambda -->|Enqueue| SQS[SQS Queue]
    SQS -->|Trigger| ProcessLambda[Processing Lambda]
    ProcessLambda -->|Store| DDB[(DynamoDB)]
    ProcessLambda -->|Notify| SNS[SNS Topic]
    SNS -->|Email| User[Email Recipients]
    Glue[Glue Job] -->|Query| DDB
    Glue -->|Write CSV| S3[S3 Bucket]
    EventBridge[EventBridge] -->|Daily Schedule| Glue
```

### Component Boundaries

**deployments/** (CDK Infrastructure):
- API Gateway configuration
- Lambda function definitions (runtime, memory, timeout)
- SQS queue configuration
- DynamoDB table schema
- SNS topic setup
- Glue job definition
- EventBridge schedule
- IAM roles and permissions
- Environment variable injection

**lambda/** (Business Logic):
- Request validation
- Payment processing logic
- DynamoDB operations
- SNS publishing
- Error handling
- Logging

**Glue Script**:
- Transaction querying
- CSV formatting
- S3 file writing

### Technology Stack

- **Runtime**: Python 3.13
- **Infrastructure**: AWS CDK (Python)
- **Compute**: AWS Lambda
- **API**: Amazon API Gateway (REST API)
- **Queue**: Amazon SQS (Standard Queue)
- **Database**: Amazon DynamoDB
- **Notifications**: Amazon SNS
- **ETL**: AWS Glue (Python Shell Job)
- **Storage**: Amazon S3
- **Scheduling**: Amazon EventBridge
- **Logging**: Amazon CloudWatch Logs
- **Metrics**: Amazon CloudWatch Metrics

## Components and Interfaces

### 1. Payment Ingestion Lambda

**File**: `lambda/payments/ingestion/payment_ingestion_handler.py`

**Responsibility**: Receive payment requests from API Gateway, perform basic validation, and enqueue to SQS.

**Interface**:
```python
def payment_ingestion_handler(event: dict, context: Any) -> dict:
    """
    Handles incoming payment requests from API Gateway.
    
    Args:
        event: API Gateway proxy event containing payment request
        context: Lambda context object
        
    Returns:
        API Gateway proxy response with status code and body
    """
```

**Input Schema** (API Gateway Event Body):
```json
{
  "amount": "number (positive, up to 2 decimal places)",
  "currency": "string (ISO 4217 code, e.g., USD, EUR)",
  "customer_email": "string (valid email format)",
  "description": "string (optional, max 500 chars)",
  "metadata": "object (optional, key-value pairs)"
}
```

**Output Schema** (Success - HTTP 202):
```json
{
  "transaction_id": "string (UUID)",
  "status": "QUEUED",
  "message": "Payment request accepted for processing"
}
```

**Output Schema** (Error - HTTP 400):
```json
{
  "code": "INVALID_REQUEST",
  "message": "string (human-readable error)",
  "details": {
    "field": "string (field name)",
    "error": "string (validation error)"
  }
}
```

**Environment Variables**:
- `PAYMENT_QUEUE_URL`: SQS queue URL for payment requests

**Error Handling**:
- Invalid JSON → HTTP 400
- Missing required fields → HTTP 400
- SQS unavailable → HTTP 503
- Unexpected errors → HTTP 500

### 2. Payment Processing Lambda

**File**: `lambda/payments/processing/payment_processing_handler.py`

**Responsibility**: Process payment requests from SQS, validate business rules, store in DynamoDB, and publish notifications.

**Interface**:
```python
def payment_processing_handler(event: dict, context: Any) -> dict:
    """
    Processes payment requests from SQS queue.
    
    Args:
        event: SQS event containing batch of payment messages
        context: Lambda context object
        
    Returns:
        Batch item failures for partial batch failure handling
    """
```

**Processing Steps**:
1. Parse SQS message batch
2. For each message:
   - Validate payment request structure
   - Validate business rules (amount > 0, valid currency)
   - Generate transaction record
   - Store in DynamoDB
   - Publish SNS notification
   - Log outcome
3. Return failed message IDs for retry

**Environment Variables**:
- `TRANSACTION_TABLE_NAME`: DynamoDB table name
- `NOTIFICATION_TOPIC_ARN`: SNS topic ARN

**Error Handling**:
- Validation errors → Log and skip (dead letter queue)
- DynamoDB errors → Retry (return message ID in batch failures)
- SNS errors → Log but continue (notification is non-critical)

### 3. SQS Queue

**Configuration**:
- Queue Type: Standard
- Visibility Timeout: 60 seconds (2x Lambda timeout)
- Message Retention: 4 days
- Dead Letter Queue: Yes (after 3 retries)
- Batch Size: 10 messages
- Batch Window: 5 seconds

### 4. DynamoDB Table

**Table Name**: `{environment}-payments-transactions`

**Schema**:
```python
{
  "transaction_id": "string (partition key, UUID)",
  "timestamp": "string (sort key, ISO 8601 format)",
  "amount": "number (Decimal)",
  "currency": "string (ISO 4217)",
  "customer_email": "string",
  "description": "string (optional)",
  "metadata": "map (optional)",
  "status": "string (COMPLETED, FAILED)",
  "processing_timestamp": "string (ISO 8601)",
  "date": "string (YYYY-MM-DD for GSI)"
}
```

**Indexes**:
- Primary: `transaction_id` (partition key) + `timestamp` (sort key)
- GSI: `date` (partition key) + `timestamp` (sort key) - for EOD queries

**Capacity**: On-demand billing mode

### 5. SNS Topic

**Topic Name**: `{environment}-payment-notifications`

**Message Format**:
```json
{
  "transaction_id": "string",
  "status": "string (COMPLETED, FAILED)",
  "amount": "number",
  "currency": "string",
  "timestamp": "string (ISO 8601)"
}
```

**Subscriptions**: Email (configured via CDK or console)

### 6. EOD Glue Job

**File**: `glue/eod_generator.py`

**Responsibility**: Query DynamoDB for previous day's transactions and generate CSV file in S3.

**Interface**:
```python
def generate_eod_file(date: str, table_name: str, bucket_name: str) -> None:
    """
    Generates EOD CSV file for specified date.
    
    Args:
        date: Date in YYYY-MM-DD format
        table_name: DynamoDB table name
        bucket_name: S3 bucket name for output
    """
```

**CSV Format**:
```csv
transaction_id,timestamp,amount,currency,customer_email,description,status
uuid-1,2024-01-15T10:30:00Z,100.50,USD,customer@example.com,Payment for order,COMPLETED
uuid-2,2024-01-15T11:45:00Z,250.00,EUR,another@example.com,Subscription,COMPLETED
```

**Output Location**: `s3://{bucket}/eod-files/eod-{YYYY-MM-DD}.csv`

**Schedule**: Daily at 1:00 AM UTC (via EventBridge)

**Environment Variables**:
- `TRANSACTION_TABLE_NAME`: DynamoDB table name
- `EOD_BUCKET_NAME`: S3 bucket name

**Error Handling**:
- DynamoDB query errors → Retry with exponential backoff
- S3 write errors → Retry with exponential backoff
- No transactions → Create empty CSV with headers
- Job timeout → Alert via CloudWatch alarm

## Data Models

### PaymentRequest

```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional, Dict, Any

@dataclass
class PaymentRequest:
    """Represents an incoming payment request."""
    amount: Decimal
    currency: str
    customer_email: str
    description: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def validate(self) -> list[str]:
        """
        Validates the payment request.
        
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        
        if self.amount <= 0:
            errors.append("Amount must be greater than zero")
        
        if len(self.currency) != 3:
            errors.append("Currency must be a 3-letter ISO 4217 code")
        
        if not self._is_valid_email(self.customer_email):
            errors.append("Invalid email format")
        
        if self.description and len(self.description) > 500:
            errors.append("Description must not exceed 500 characters")
        
        return errors
    
    @staticmethod
    def _is_valid_email(email: str) -> bool:
        """Basic email validation."""
        return "@" in email and "." in email.split("@")[1]
```

### Transaction

```python
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Optional, Dict, Any
import uuid

@dataclass
class Transaction:
    """Represents a stored payment transaction."""
    transaction_id: str
    timestamp: str
    amount: Decimal
    currency: str
    customer_email: str
    status: str
    processing_timestamp: str
    date: str
    description: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    @classmethod
    def from_payment_request(cls, request: PaymentRequest) -> "Transaction":
        """
        Creates a Transaction from a PaymentRequest.
        
        Args:
            request: Validated payment request
            
        Returns:
            New Transaction instance
        """
        now = datetime.utcnow()
        return cls(
            transaction_id=str(uuid.uuid4()),
            timestamp=now.isoformat() + "Z",
            amount=request.amount,
            currency=request.currency,
            customer_email=request.customer_email,
            description=request.description,
            metadata=request.metadata,
            status="COMPLETED",
            processing_timestamp=now.isoformat() + "Z",
            date=now.strftime("%Y-%m-%d")
        )
    
    def to_dynamodb_item(self) -> dict:
        """Converts transaction to DynamoDB item format."""
        item = {
            "transaction_id": self.transaction_id,
            "timestamp": self.timestamp,
            "amount": str(self.amount),
            "currency": self.currency,
            "customer_email": self.customer_email,
            "status": self.status,
            "processing_timestamp": self.processing_timestamp,
            "date": self.date
        }
        
        if self.description:
            item["description"] = self.description
        
        if self.metadata:
            item["metadata"] = self.metadata
        
        return item
```

### EODRecord

```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

@dataclass
class EODRecord:
    """Represents a transaction record in the EOD file."""
    transaction_id: str
    timestamp: str
    amount: Decimal
    currency: str
    customer_email: str
    description: Optional[str]
    status: str
    
    def to_csv_row(self) -> list[str]:
        """Converts record to CSV row format."""
        return [
            self.transaction_id,
            self.timestamp,
            str(self.amount),
            self.currency,
            self.customer_email,
            self.description or "",
            self.status
        ]
```


## Correctness Properties

A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.

### Property 1: Request Validation Completeness

*For any* payment request, validation should reject requests with missing required fields, non-positive amounts, or invalid currency codes, and accept requests that satisfy all validation rules.

**Validates: Requirements 1.2, 3.1, 3.2, 3.3**

### Property 2: Valid Request Queuing

*For any* valid payment request submitted to the API, the request should be successfully placed on the Payment_Queue.

**Validates: Requirements 1.3**

### Property 3: Successful Response Format

*For any* payment request that is successfully queued, the API response should have HTTP status 202 and include a valid transaction identifier.

**Validates: Requirements 1.4**

### Property 4: Invalid Request Error Response

*For any* invalid payment request, the API should return HTTP status 400 with a structured error response containing error code, message, and details.

**Validates: Requirements 1.5**

### Property 5: Processing Failure Retry Signal

*For any* payment message that fails processing due to retryable errors (DynamoDB unavailable), the processor should signal the failure to allow SQS retry.

**Validates: Requirements 2.4, 9.2**

### Property 6: Validation Failure Logging

*For any* payment request that fails validation, the processor should log the validation error with the transaction identifier.

**Validates: Requirements 3.4**

### Property 7: Valid Request Storage Flow

*For any* payment request that passes validation, the processor should proceed to store the transaction in DynamoDB.

**Validates: Requirements 3.5, 4.1**

### Property 8: Transaction Identifier Uniqueness

*For any* set of payment transactions processed, each transaction should receive a unique transaction identifier.

**Validates: Requirements 4.2**

### Property 9: Transaction Data Round-Trip

*For any* valid payment request, storing it as a transaction and then retrieving it from DynamoDB should preserve all essential data (amount, currency, customer_email, description, metadata).

**Validates: Requirements 4.4**

### Property 10: Transaction Status Marking

*For any* transaction that is successfully stored, the status field should be set to "COMPLETED".

**Validates: Requirements 4.5**

### Property 11: Notification Publishing

*For any* transaction that is successfully stored, a notification should be published to SNS containing the transaction identifier and status.

**Validates: Requirements 5.1, 5.2**

### Property 12: Notification Failure Resilience

*For any* transaction where SNS notification publishing fails, the transaction should still be stored successfully and the error should be logged.

**Validates: Requirements 5.4, 9.3**

### Property 13: EOD Date Filtering

*For any* date, the EOD generator should query and return only transactions from that specific date.

**Validates: Requirements 6.2**

### Property 14: CSV Format Consistency

*For any* set of transactions, the generated CSV should have the correct headers and each transaction should be formatted as a valid CSV row with all required fields.

**Validates: Requirements 6.3**

### Property 15: EOD Filename Format

*For any* date, the generated EOD file should be named with the pattern `eod-{YYYY-MM-DD}.csv`.

**Validates: Requirements 6.4**

### Property 16: Request Lifecycle Logging

*For any* payment request processed by a Lambda function, there should be log entries for request start (with identifier and timestamp) and completion (with duration and outcome).

**Validates: Requirements 7.1, 7.2**

### Property 17: Error Logging Completeness

*For any* error that occurs during processing, the error log should contain the error message, stack trace, and request context.

**Validates: Requirements 7.3**

### Property 18: Sensitive Data Exclusion from Logs

*For any* log entry generated by the system, it should not contain sensitive payment information patterns (card numbers, CVV codes).

**Validates: Requirements 7.5, 10.3**

### Property 19: Environment Variable Validation

*For any* Lambda function, if a required environment variable is missing at startup, the function should fail immediately with a clear error message indicating which variable is missing.

**Validates: Requirements 8.6**

### Property 20: Exponential Backoff Implementation

*For any* retryable error, the retry mechanism should implement exponential backoff with increasing delays between retry attempts.

**Validates: Requirements 9.5**

### Property 21: Internal Resource Identifier Exclusion

*For any* API response, it should not expose internal AWS resource identifiers such as ARNs, table names, or queue URLs.

**Validates: Requirements 10.2**

## Error Handling

### Error Categories

**1. Client Errors (4xx)**
- Invalid request structure → HTTP 400
- Missing required fields → HTTP 400
- Invalid field values → HTTP 400
- Malformed JSON → HTTP 400

**2. Server Errors (5xx)**
- SQS unavailable → HTTP 503
- Unexpected errors → HTTP 500

**3. Processing Errors**
- Validation failures → Log and skip (send to DLQ)
- DynamoDB errors → Retry via SQS
- SNS errors → Log and continue

**4. ETL Errors**
- Query errors → Retry with exponential backoff
- S3 write errors → Retry with exponential backoff
- Job timeout → Alert via CloudWatch

### Error Response Format

All API errors follow this structure:
```json
{
  "code": "ERROR_CODE",
  "message": "Human-readable error message",
  "details": {
    "field": "field_name",
    "error": "specific validation error"
  }
}
```

### Retry Strategy

**Retryable Errors**:
- DynamoDB throttling or unavailability
- S3 throttling or unavailability
- Transient network errors

**Non-Retryable Errors**:
- Validation failures
- Malformed requests
- Business rule violations

**Backoff Configuration**:
- Initial delay: 1 second
- Maximum delay: 60 seconds
- Multiplier: 2
- Maximum attempts: 3

### Dead Letter Queue

Messages that fail processing after 3 retry attempts are sent to a Dead Letter Queue for manual investigation.

## Testing Strategy

### Dual Testing Approach

This project requires both unit tests and property-based tests to ensure comprehensive coverage:

- **Unit tests**: Verify specific examples, edge cases, and error conditions
- **Property tests**: Verify universal properties across all inputs

Both testing approaches are complementary and necessary. Unit tests catch concrete bugs in specific scenarios, while property tests verify general correctness across a wide range of inputs.

### Property-Based Testing

**Library**: Use `hypothesis` for Python property-based testing

**Configuration**:
- Minimum 100 iterations per property test
- Each test must reference its design document property
- Tag format: `# Feature: payment-api-poc, Property {number}: {property_text}`

**Property Test Coverage**:
Each correctness property listed above must be implemented as a single property-based test. The test should:
1. Generate random valid/invalid inputs as appropriate
2. Execute the system behavior
3. Assert the property holds
4. Reference the property number in a comment

**Example Property Test Structure**:
```python
from hypothesis import given, strategies as st

# Feature: payment-api-poc, Property 1: Request Validation Completeness
@given(st.builds(PaymentRequest, 
                 amount=st.decimals(min_value=-100, max_value=1000),
                 currency=st.text(min_size=0, max_size=5)))
def test_request_validation_completeness(payment_request):
    errors = payment_request.validate()
    
    # Should reject non-positive amounts
    if payment_request.amount <= 0:
        assert len(errors) > 0
    
    # Should reject invalid currency codes
    if len(payment_request.currency) != 3:
        assert len(errors) > 0
    
    # Should accept valid requests
    if payment_request.amount > 0 and len(payment_request.currency) == 3:
        assert len(errors) == 0
```

### Unit Testing

**Focus Areas**:
- Specific edge cases (empty transaction list, malformed JSON)
- Integration points (API Gateway event parsing, SQS message handling)
- Error conditions (missing environment variables, service unavailability)
- Example scenarios from requirements

**Balance**:
Avoid writing too many unit tests for scenarios already covered by property tests. Focus unit tests on:
- Concrete examples that demonstrate correct behavior
- Edge cases that are difficult to express as properties
- Integration with AWS services (using mocks)

### Test Organization

```
tests/
├── unit/
│   ├── test_ingestion_handler.py
│   ├── test_processing_handler.py
│   └── test_eod_generator.py
├── property/
│   ├── test_validation_properties.py
│   ├── test_storage_properties.py
│   └── test_eod_properties.py
└── integration/
    └── test_end_to_end_flow.py
```

### Mocking Strategy

**AWS Services to Mock**:
- SQS (boto3 client)
- DynamoDB (boto3 client)
- SNS (boto3 client)
- S3 (boto3 client)

**Use `moto` library** for AWS service mocking in tests.

### Edge Cases to Test

1. Empty transaction list for EOD generation
2. Missing optional fields (description, metadata)
3. Very large amounts (test Decimal precision)
4. Special characters in description
5. Empty string values
6. Null/None values in optional fields
7. Concurrent transaction processing
8. Duplicate transaction IDs (should never happen)

### Integration Testing

**End-to-End Flow Test**:
1. Submit payment request to API
2. Verify message in SQS
3. Process message
4. Verify transaction in DynamoDB
5. Verify SNS notification
6. Run EOD generator
7. Verify CSV in S3

This test should use mocked AWS services but exercise the complete flow.

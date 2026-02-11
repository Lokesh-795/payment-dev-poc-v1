# Implementation Plan: Payment API POC

## Overview

This implementation plan breaks down the payment API POC into discrete coding tasks that build incrementally. The approach follows strict architectural boundaries: infrastructure in deployments/, business logic in lambda/, with all resource identifiers passed via environment variables.

The implementation follows this sequence:
1. Set up project structure and shared utilities
2. Implement ingestion Lambda and API
3. Implement processing Lambda
4. Implement EOD Glue job
5. Wire everything together with CDK infrastructure
6. Add comprehensive testing

## Tasks

- [x] 1. Set up project structure and shared utilities
  - Create directory structure: `lambda/payments/ingestion/`, `lambda/payments/processing/`, `glue/`, `tests/unit/`, `tests/property/`
  - Create shared utilities in `lambda/shared/`: logging helper, error response formatter
  - Set up Python dependencies: boto3, hypothesis (for property testing)
  - _Requirements: 7.1, 7.2, 7.3_

- [ ] 2. Implement data models
  - [x] 2.1 Create PaymentRequest data model with validation
    - Implement `PaymentRequest` dataclass in `lambda/payments/models.py`
    - Add validation method for amount, currency, email, description
    - Include email validation helper
    - _Requirements: 1.2, 3.1, 3.2, 3.3_
  
  - [ ]* 2.2 Write property test for PaymentRequest validation
    - **Property 1: Request Validation Completeness**
    - **Validates: Requirements 1.2, 3.1, 3.2, 3.3**
  
  - [x] 2.3 Create Transaction data model
    - Implement `Transaction` dataclass in `lambda/payments/models.py`
    - Add `from_payment_request` factory method
    - Add `to_dynamodb_item` serialization method
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_
  
  - [ ]* 2.4 Write property test for Transaction model
    - **Property 9: Transaction Data Round-Trip**
    - **Validates: Requirements 4.4**
  
  - [x] 2.5 Create EODRecord data model
    - Implement `EODRecord` dataclass in `glue/models.py`
    - Add `to_csv_row` method
    - _Requirements: 6.3_

- [ ] 3. Implement payment ingestion Lambda
  - [x] 3.1 Create environment variable validation
    - Implement startup validation for `PAYMENT_QUEUE_URL`
    - Fail fast with clear error if missing
    - _Requirements: 8.1, 8.6_
  
  - [ ]* 3.2 Write unit test for environment variable validation
    - Test missing PAYMENT_QUEUE_URL causes immediate failure
    - _Requirements: 8.1, 8.6_
  
  - [x] 3.3 Implement request parsing and validation
    - Parse API Gateway event body
    - Create PaymentRequest from parsed JSON
    - Handle malformed JSON with HTTP 400
    - _Requirements: 1.2, 3.1_
  
  - [x] 3.4 Implement SQS message publishing
    - Generate transaction ID (UUID)
    - Send message to SQS queue
    - Handle SQS errors with HTTP 503
    - _Requirements: 1.3, 9.1_
  
  - [x] 3.5 Implement response formatting
    - Return HTTP 202 with transaction ID on success
    - Return HTTP 400 with error details on validation failure
    - Return HTTP 503 on SQS unavailability
    - _Requirements: 1.4, 1.5_
  
  - [x] 3.6 Add request lifecycle logging
    - Log request start with identifier and timestamp
    - Log request completion with duration and outcome
    - _Requirements: 7.1, 7.2_
  
  - [x] 3.7 Create main handler function
    - Wire together parsing, validation, queuing, response
    - Implement in `lambda/payments/ingestion/payment_ingestion_handler.py`
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_
  
  - [ ]* 3.8 Write property tests for ingestion handler
    - **Property 2: Valid Request Queuing**
    - **Property 3: Successful Response Format**
    - **Property 4: Invalid Request Error Response**
    - **Property 21: Internal Resource Identifier Exclusion**
    - **Validates: Requirements 1.3, 1.4, 1.5, 10.2**
  
  - [ ]* 3.9 Write unit tests for ingestion handler edge cases
    - Test malformed JSON handling
    - Test SQS unavailability error response
    - Test missing optional fields
    - _Requirements: 1.5, 9.1_

- [x] 4. Checkpoint - Ensure ingestion Lambda tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 5. Implement payment processing Lambda
  - [x] 5.1 Create environment variable validation
    - Implement startup validation for `TRANSACTION_TABLE_NAME` and `NOTIFICATION_TOPIC_ARN`
    - Fail fast with clear error if missing
    - _Requirements: 8.2, 8.3, 8.6_
  
  - [x] 5.2 Implement SQS message parsing
    - Parse SQS event batch
    - Extract payment request from each message
    - Handle malformed messages
    - _Requirements: 2.2_
  
  - [x] 5.3 Implement payment validation
    - Validate required fields
    - Validate amount > 0
    - Validate currency code (3 letters)
    - Log validation failures with transaction ID
    - _Requirements: 3.1, 3.2, 3.3, 3.4_
  
  - [ ]* 5.4 Write property test for validation logging
    - **Property 6: Validation Failure Logging**
    - **Validates: Requirements 3.4**
  
  - [x] 5.5 Implement DynamoDB transaction storage
    - Create Transaction from PaymentRequest
    - Store in DynamoDB with unique ID and timestamp
    - Mark status as COMPLETED
    - Handle DynamoDB errors for retry
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 9.2_
  
  - [ ]* 5.6 Write property tests for transaction storage
    - **Property 7: Valid Request Storage Flow**
    - **Property 8: Transaction Identifier Uniqueness**
    - **Property 10: Transaction Status Marking**
    - **Validates: Requirements 3.5, 4.1, 4.2, 4.5**
  
  - [x] 5.7 Implement SNS notification publishing
    - Publish notification with transaction ID and status
    - Handle SNS errors gracefully (log but continue)
    - _Requirements: 5.1, 5.2, 5.4, 9.3_
  
  - [ ]* 5.8 Write property tests for notification handling
    - **Property 11: Notification Publishing**
    - **Property 12: Notification Failure Resilience**
    - **Validates: Requirements 5.1, 5.2, 5.4, 9.3**
  
  - [x] 5.9 Implement batch failure handling
    - Return failed message IDs for retry
    - Implement exponential backoff logic
    - _Requirements: 2.4, 9.5_
  
  - [ ]* 5.10 Write property tests for retry behavior
    - **Property 5: Processing Failure Retry Signal**
    - **Property 20: Exponential Backoff Implementation**
    - **Validates: Requirements 2.4, 9.2, 9.5**
  
  - [x] 5.11 Add comprehensive logging
    - Log processing start and completion
    - Log errors with stack trace and context
    - Ensure no sensitive data in logs
    - _Requirements: 7.1, 7.2, 7.3, 7.5_
  
  - [ ]* 5.12 Write property test for logging
    - **Property 16: Request Lifecycle Logging**
    - **Property 17: Error Logging Completeness**
    - **Property 18: Sensitive Data Exclusion from Logs**
    - **Validates: Requirements 7.1, 7.2, 7.3, 7.5, 10.3**
  
  - [x] 5.13 Create main handler function
    - Wire together parsing, validation, storage, notification
    - Implement in `lambda/payments/processing/payment_processing_handler.py`
    - _Requirements: 2.1, 2.2, 2.3, 2.4_
  
  - [ ]* 5.14 Write unit tests for processing handler edge cases
    - Test DynamoDB unavailability
    - Test SNS failure with continued processing
    - Test empty message batch
    - _Requirements: 9.2, 9.3_

- [x] 6. Checkpoint - Ensure processing Lambda tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 7. Implement EOD Glue job
  - [x] 7.1 Create environment variable validation
    - Validate `TRANSACTION_TABLE_NAME` and `EOD_BUCKET_NAME`
    - Fail fast with clear error if missing
    - _Requirements: 8.4, 8.5, 8.6_
  
  - [x] 7.2 Implement DynamoDB query for date range
    - Query transactions by date using GSI
    - Handle pagination for large result sets
    - Implement retry with exponential backoff
    - _Requirements: 6.2, 9.4_
  
  - [ ]* 7.3 Write property test for date filtering
    - **Property 13: EOD Date Filtering**
    - **Validates: Requirements 6.2**
  
  - [x] 7.4 Implement CSV formatting
    - Create CSV with headers
    - Format each transaction as CSV row
    - Handle empty transaction list (headers only)
    - _Requirements: 6.3, 6.5_
  
  - [ ]* 7.5 Write property test for CSV formatting
    - **Property 14: CSV Format Consistency**
    - **Validates: Requirements 6.3**
  
  - [ ]* 7.6 Write unit test for empty transaction edge case
    - Test CSV with headers only when no transactions
    - _Requirements: 6.5_
  
  - [x] 7.7 Implement S3 file writing
    - Generate filename with date: `eod-{YYYY-MM-DD}.csv`
    - Write CSV to S3 bucket
    - Implement retry with exponential backoff
    - _Requirements: 6.4, 9.4_
  
  - [ ]* 7.8 Write property test for filename format
    - **Property 15: EOD Filename Format**
    - **Validates: Requirements 6.4**
  
  - [x] 7.9 Add error handling and logging
    - Log errors with context
    - Implement CloudWatch alarm on failure
    - _Requirements: 7.3, 9.4_
  
  - [x] 7.10 Create main Glue script
    - Wire together querying, formatting, writing
    - Implement in `glue/eod_generator.py`
    - _Requirements: 6.1, 6.2, 6.3, 6.4_

- [~] 8. Checkpoint - Ensure EOD job tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 9. Implement CDK infrastructure
  - [x] 9.1 Create DynamoDB table construct
    - Define table with partition key (transaction_id) and sort key (timestamp)
    - Add GSI for date-based queries
    - Configure on-demand billing
    - Set table name with environment prefix
    - Pass table name to Lambdas via environment variable
    - _Requirements: 4.1, 6.2, 8.2, 8.4_
  
  - [x] 9.2 Create SQS queue construct
    - Configure standard queue with 4-day retention
    - Set visibility timeout to 60 seconds
    - Configure dead letter queue after 3 retries
    - Pass queue URL to ingestion Lambda via environment variable
    - _Requirements: 2.5, 8.1_
  
  - [x] 9.3 Create SNS topic construct
    - Create topic for payment notifications
    - Pass topic ARN to processing Lambda via environment variable
    - _Requirements: 5.1, 8.3_
  
  - [x] 9.4 Create S3 bucket construct
    - Create bucket for EOD files
    - Configure lifecycle policies if needed
    - Pass bucket name to Glue job via environment variable
    - _Requirements: 6.4, 8.5_
  
  - [x] 9.5 Create ingestion Lambda construct
    - Define Lambda with Python 3.13 runtime
    - Set timeout to 30 seconds
    - Inject PAYMENT_QUEUE_URL environment variable
    - Grant SQS send message permissions
    - _Requirements: 1.1, 8.1_
  
  - [x] 9.6 Create API Gateway construct
    - Define REST API with POST /payments endpoint
    - Integrate with ingestion Lambda
    - Configure CORS if needed
    - _Requirements: 1.1_
  
  - [x] 9.7 Create processing Lambda construct
    - Define Lambda with Python 3.13 runtime
    - Set timeout to 30 seconds
    - Configure SQS trigger with batch size 10
    - Inject TRANSACTION_TABLE_NAME and NOTIFICATION_TOPIC_ARN environment variables
    - Grant DynamoDB write and SNS publish permissions
    - _Requirements: 2.1, 8.2, 8.3_
  
  - [x] 9.8 Create Glue job construct
    - Define Python shell job
    - Set timeout to 15 minutes
    - Inject TRANSACTION_TABLE_NAME and EOD_BUCKET_NAME environment variables
    - Grant DynamoDB read and S3 write permissions
    - _Requirements: 6.1, 8.4, 8.5_
  
  - [x] 9.9 Create EventBridge schedule
    - Schedule Glue job to run daily at 1:00 AM UTC
    - _Requirements: 6.1_
  
  - [x] 9.10 Configure CloudWatch logging
    - Enable log groups for all Lambdas and Glue job
    - Set retention period
    - _Requirements: 7.1, 7.2, 7.3_
  
  - [x] 9.11 Create main CDK stack
    - Wire all constructs together in `deployments/payment_poc_stack.py`
    - Follow least privilege IAM principles
    - Output API Gateway URL
    - _Requirements: 10.1_

- [ ] 10. Write integration tests
  - [ ]* 10.1 Create end-to-end integration test
    - Mock AWS services with moto
    - Test complete flow: API → SQS → Processing → DynamoDB → SNS
    - Test EOD generation from stored transactions
    - _Requirements: All_

- [x] 11. Final checkpoint - Ensure all tests pass
  - Run all unit tests, property tests, and integration tests
  - Verify CDK synth succeeds
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties with minimum 100 iterations
- Unit tests validate specific examples and edge cases
- All Lambda code must remain in lambda/ directory
- All CDK infrastructure must remain in deployments/ directory
- No Lambda code should import from deployments/
- All AWS resource identifiers passed via environment variables
- Follow naming conventions: kebab-case for resources, snake_case for Python code

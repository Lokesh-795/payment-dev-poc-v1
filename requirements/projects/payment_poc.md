design and implement a working solution to a expose payment api and generate an end-to-end(EOD) file in S3, leveraging AWS services and best practices .



Workflow Overview (POC)

This Proof of Concept demonstrates a basic end-to-end payment processing flow using AWS serverless services.



The goal is to:

Accept payment requests.

Process them asynchronously.

Store transactions.

Notify users by email.

Generate a daily EOD file in S3.

Log all activity.

1. Payment API Endpoint

Expose a REST endpoint to receive payment requests.

Technology stack:

API Gateway

AWS Lambda (Python 3.13)

Flow: Client → API Gateway → Lambda

Lambda performs simple validation and sends the request to SQS.

2. Asynchronous Processing

Payment requests are placed onto an SQS queue.

This decouples API traffic from backend processing.

Technology stack:

AWS Lambda

Amazon SQS

Flow: Lambda → SQS

3. Validation & Processing

A second Lambda is triggered by SQS.

It performs:

Payload validation.

Business rule checks.

Email notification via SNS.

Transaction storage in DynamoDB.

Technology stack:

AWS Lambda

Amazon SNS

Amazon DynamoDB

Flow: SQS → Lambda → SNS + DynamoDB

4. EOD File Generation

Once per day, AWS Glue runs to extract payment data.

It creates a flat file in S3 containing that day’s transactions.

File format: CSV.

Output location: Amazon S3.

Flow: Glue → S3

5. Logging & Monitoring

All Lambda functions and Glue jobs write logs to CloudWatch.

Basic metrics are tracked:

Errors

Processing time (milliseconds)

Queue depth (messages)
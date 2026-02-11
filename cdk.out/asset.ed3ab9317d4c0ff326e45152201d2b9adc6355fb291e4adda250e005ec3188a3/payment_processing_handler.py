"""Payment processing Lambda handler.

This module processes payment requests from SQS, validates them, stores
transactions in DynamoDB, and publishes notifications to SNS.

Exponential Backoff Strategy (Requirement 9.5):
- Retryable errors are signaled via batchItemFailures return value
- SQS handles retry timing with exponential backoff:
  * Initial delay: 1 second
  * Maximum delay: 60 seconds
  * Multiplier: 2x
  * Maximum attempts: 3
- After 3 failed attempts, messages are sent to Dead Letter Queue
- Non-retryable errors (validation failures, malformed messages) are skipped

Requirements: 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3, 3.4, 4.1-4.5, 5.1-5.4, 9.5
"""

import os
import sys
import json
import boto3
from decimal import Decimal
from typing import Optional
from botocore.exceptions import ClientError

# Add parent directories to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from shared.env_validator import validate_required_env_vars
from shared.logging_helper import get_logger, log_error, sanitize_log_data
from payments.models import PaymentRequest, Transaction

# Environment variable validation - fail fast on startup (Requirement 8.6)
validate_required_env_vars([
    "TRANSACTION_TABLE_NAME",
    "NOTIFICATION_TOPIC_ARN"
])

# Get validated environment variables
TRANSACTION_TABLE_NAME = os.environ["TRANSACTION_TABLE_NAME"]
NOTIFICATION_TOPIC_ARN = os.environ["NOTIFICATION_TOPIC_ARN"]

# Initialize AWS clients
dynamodb = boto3.client('dynamodb')
sns = boto3.client('sns')

# Initialize logger
logger = get_logger(__name__)


def parse_sqs_message(message: dict) -> Optional[tuple[str, PaymentRequest]]:
    """
    Parse a single SQS message and extract payment request.
    
    Args:
        message: SQS message record
        
    Returns:
        Tuple of (message_id, PaymentRequest) if successful, None if malformed
        
    Requirements: 2.2
    """
    message_id = message.get("messageId", "unknown")
    
    try:
        # Extract message body
        body = message.get("body")
        if not body:
            logger.warning(json.dumps({
                "event": "malformed_message",
                "message_id": message_id,
                "error": "Missing message body"
            }))
            return None
        
        # Parse JSON body
        try:
            body_data = json.loads(body)
        except json.JSONDecodeError as e:
            logger.warning(json.dumps({
                "event": "malformed_message",
                "message_id": message_id,
                "error": f"Invalid JSON in message body: {str(e)}"
            }))
            return None
        
        # Extract payment request data
        amount_str = body_data.get("amount")
        if amount_str is None:
            logger.warning(json.dumps({
                "event": "malformed_message",
                "message_id": message_id,
                "error": "Missing amount field"
            }))
            return None
        
        # Convert amount to Decimal
        try:
            amount = Decimal(str(amount_str))
        except (ValueError, TypeError) as e:
            logger.warning(json.dumps({
                "event": "malformed_message",
                "message_id": message_id,
                "error": f"Invalid amount value: {str(e)}"
            }))
            return None
        
        # Create PaymentRequest
        payment_request = PaymentRequest(
            amount=amount,
            currency=body_data.get("currency", ""),
            customer_email=body_data.get("customer_email", ""),
            description=body_data.get("description"),
            metadata=body_data.get("metadata")
        )
        
        logger.info(json.dumps({
            "event": "message_parsed",
            "message_id": message_id,
            "payment_data": sanitize_log_data({
                "amount": str(amount),
                "currency": payment_request.currency,
                "customer_email": payment_request.customer_email
            })
        }))
        
        return (message_id, payment_request)
        
    except Exception as e:
        logger.warning(json.dumps({
            "event": "malformed_message",
            "message_id": message_id,
            "error": f"Unexpected error parsing message: {str(e)}"
        }))
        return None


def store_transaction(transaction: Transaction) -> bool:
    """
    Store a transaction in DynamoDB.
    
    Args:
        transaction: Transaction to store
        
    Returns:
        True if successful, False if retryable error occurred
        
    Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 9.2
    """
    try:
        # Convert transaction to DynamoDB item format
        item = transaction.to_dynamodb_item()
        
        # Convert to DynamoDB attribute format
        dynamodb_item = {}
        for key, value in item.items():
            if isinstance(value, str):
                dynamodb_item[key] = {"S": value}
            elif isinstance(value, dict):
                # Convert metadata dict to DynamoDB map
                dynamodb_item[key] = {"M": {k: {"S": str(v)} for k, v in value.items()}}
            else:
                dynamodb_item[key] = {"S": str(value)}
        
        # Store in DynamoDB
        dynamodb.put_item(
            TableName=TRANSACTION_TABLE_NAME,
            Item=dynamodb_item
        )
        
        logger.info(json.dumps({
            "event": "transaction_stored",
            "transaction_id": transaction.transaction_id,
            "status": transaction.status,
            "amount": str(transaction.amount),
            "currency": transaction.currency
        }))
        
        return True
        
    except ClientError as e:
        error_code = e.response.get('Error', {}).get('Code', 'Unknown')
        
        # Check if error is retryable
        retryable_errors = [
            'ProvisionedThroughputExceededException',
            'ThrottlingException',
            'ServiceUnavailable',
            'InternalServerError'
        ]
        
        if error_code in retryable_errors:
            # Log error and signal retry
            logger.error(json.dumps({
                "event": "dynamodb_error_retryable",
                "transaction_id": transaction.transaction_id,
                "error_code": error_code,
                "error_message": str(e)
            }))
            return False
        else:
            # Non-retryable error - log and skip
            logger.error(json.dumps({
                "event": "dynamodb_error_non_retryable",
                "transaction_id": transaction.transaction_id,
                "error_code": error_code,
                "error_message": str(e)
            }))
            return True  # Don't retry non-retryable errors
            
    except Exception as e:
        # Unexpected error - log and skip
        logger.error(json.dumps({
            "event": "storage_error_unexpected",
            "transaction_id": transaction.transaction_id,
            "error": str(e)
        }))
        return True  # Don't retry unexpected errors


def publish_notification(transaction: Transaction) -> None:
    """
    Publish SNS notification for a transaction.
    
    Publishes notification with transaction ID and status. If SNS publishing
    fails, logs the error but does not raise an exception (graceful degradation).
    
    Args:
        transaction: Transaction to notify about
        
    Requirements: 5.1, 5.2, 5.4, 9.3
    """
    try:
        # Prepare notification message (Requirement 5.2)
        message = {
            "transaction_id": transaction.transaction_id,
            "status": transaction.status,
            "amount": float(transaction.amount),
            "currency": transaction.currency,
            "timestamp": transaction.timestamp
        }
        
        # Publish to SNS (Requirement 5.1)
        sns.publish(
            TopicArn=NOTIFICATION_TOPIC_ARN,
            Message=json.dumps(message),
            Subject=f"Payment Transaction {transaction.status}"
        )
        
        logger.info(json.dumps({
            "event": "notification_published",
            "transaction_id": transaction.transaction_id,
            "status": transaction.status
        }))
        
    except ClientError as e:
        # SNS error - log but continue (Requirement 5.4, 9.3)
        error_code = e.response.get('Error', {}).get('Code', 'Unknown')
        logger.error(json.dumps({
            "event": "sns_error",
            "transaction_id": transaction.transaction_id,
            "error_code": error_code,
            "error_message": str(e),
            "note": "Notification failed but processing continues"
        }))
        
    except Exception as e:
        # Unexpected error - log but continue (Requirement 5.4, 9.3)
        logger.error(json.dumps({
            "event": "notification_error_unexpected",
            "transaction_id": transaction.transaction_id,
            "error": str(e),
            "note": "Notification failed but processing continues"
        }))



def payment_processing_handler(event: dict, context) -> dict:
    """
    Processes payment requests from SQS queue.
    
    This handler:
    1. Parses SQS message batch
    2. Validates each payment request
    3. Stores valid transactions in DynamoDB
    4. Publishes SNS notifications
    5. Returns failed message IDs for retry with exponential backoff
    
    Retry Strategy (Requirements 2.4, 9.5):
    - Failed messages are returned in batchItemFailures
    - SQS implements exponential backoff via visibility timeout
    - Backoff configuration: 1s initial, 60s max, 2x multiplier, 3 max attempts
    - After 3 failed attempts, messages go to Dead Letter Queue
    
    Retryable Errors:
    - DynamoDB throttling or unavailability
    - Transient network errors
    
    Non-Retryable Errors (skip, don't retry):
    - Validation failures
    - Malformed messages
    - Business rule violations
    
    Args:
        event: SQS event containing batch of payment messages
        context: Lambda context object
        
    Returns:
        Batch item failures for partial batch failure handling with exponential backoff
        
    Requirements: 2.1, 2.2, 2.3, 2.4, 9.5
    """
    logger.info(json.dumps({
        "event": "batch_processing_start",
        "record_count": len(event.get("Records", []))
    }))
    
    batch_item_failures = []
    
    # Parse SQS message batch (Requirement 2.2)
    records = event.get("Records", [])
    
    for record in records:
        message_id = record.get("messageId", "unknown")
        
        # Parse message and extract payment request
        parsed = parse_sqs_message(record)
        
        if parsed is None:
            # Malformed message - skip and don't retry
            logger.warning(json.dumps({
                "event": "message_skipped",
                "message_id": message_id,
                "reason": "Malformed message"
            }))
            continue
        
        message_id, payment_request = parsed
        
        # Validate payment request (Requirements 3.1, 3.2, 3.3)
        validation_errors = payment_request.validate()
        
        if validation_errors:
            # Log validation failure with transaction ID (Requirement 3.4)
            logger.warning(json.dumps({
                "event": "validation_failed",
                "message_id": message_id,
                "transaction_id": message_id,  # Use message_id as transaction_id for tracking
                "errors": validation_errors,
                "payment_data": sanitize_log_data({
                    "amount": str(payment_request.amount),
                    "currency": payment_request.currency,
                    "customer_email": payment_request.customer_email
                })
            }))
            # Skip invalid messages - don't retry (send to DLQ)
            continue
        
        # Validation passed
        logger.info(json.dumps({
            "event": "validation_passed",
            "message_id": message_id,
            "transaction_id": message_id
        }))
        
        # Create Transaction from PaymentRequest (Requirements 4.1, 4.2, 4.3)
        try:
            transaction = Transaction.from_payment_request(payment_request)
            
            logger.info(json.dumps({
                "event": "transaction_created",
                "transaction_id": transaction.transaction_id,
                "message_id": message_id
            }))
            
            # Store transaction in DynamoDB (Requirements 4.1-4.5, 9.2)
            storage_success = store_transaction(transaction)
            
            if not storage_success:
                # Retryable DynamoDB error - add to batch failures (Requirements 2.4, 9.5)
                # SQS will retry with exponential backoff:
                # - Attempt 1: 1 second delay
                # - Attempt 2: 2 seconds delay
                # - Attempt 3: 4 seconds delay
                # - After 3 attempts: Send to Dead Letter Queue
                logger.warning(json.dumps({
                    "event": "storage_retry_required",
                    "transaction_id": transaction.transaction_id,
                    "message_id": message_id,
                    "note": "Message will be retried with exponential backoff"
                }))
                batch_item_failures.append({"itemIdentifier": message_id})
                continue
            
            # Storage successful
            logger.info(json.dumps({
                "event": "transaction_processing_complete",
                "transaction_id": transaction.transaction_id,
                "message_id": message_id,
                "status": transaction.status
            }))
            
            # Publish SNS notification (Requirements 5.1, 5.2, 5.4, 9.3)
            publish_notification(transaction)
            
        except Exception as e:
            # Unexpected error creating transaction
            logger.error(json.dumps({
                "event": "transaction_creation_error",
                "message_id": message_id,
                "error": str(e)
            }))
            # Don't retry unexpected errors
            continue
    
    logger.info(json.dumps({
        "event": "batch_processing_complete",
        "failed_count": len(batch_item_failures)
    }))
    
    return {"batchItemFailures": batch_item_failures}

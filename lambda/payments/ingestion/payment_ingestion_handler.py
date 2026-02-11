"""Payment ingestion Lambda handler.

This Lambda function receives payment requests from API Gateway,
validates them, and queues them to SQS for asynchronous processing.

Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 8.1, 8.6
"""

import json
import uuid
from typing import Any

import boto3
from botocore.exceptions import ClientError

from shared.env_validator import validate_required_env_vars, get_required_env_var
from shared.logging_helper import (
    get_logger,
    log_request_start,
    log_request_complete,
    log_error,
)
from shared.error_response import (
    format_error_response,
    format_success_response,
    format_validation_error,
    format_service_unavailable_error,
    format_internal_error,
    sanitize_response,
)
from payments.models import PaymentRequest

# Initialize logger
logger = get_logger(__name__)

# Validate environment variables at module load time (startup)
# Requirement 8.6: Fail fast with clear error if missing
validate_required_env_vars(["PAYMENT_QUEUE_URL"])

# Get environment variables after validation
PAYMENT_QUEUE_URL = get_required_env_var("PAYMENT_QUEUE_URL")

# Initialize SQS client
sqs_client = boto3.client("sqs")


def payment_ingestion_handler(event: dict, context: Any) -> dict:
    """
    Handles incoming payment requests from API Gateway.
    
    This handler implements the payment ingestion flow:
    1. Parse and validate the request
    2. Queue the payment request to SQS
    3. Return appropriate response
    
    Requirements:
    - 1.1: POST endpoint at /payments
    - 1.2: Validate request structure
    - 1.3: Place valid requests on Payment_Queue
    - 1.4: Return HTTP 202 with transaction ID on success
    - 1.5: Return HTTP 400 on validation failure
    - 8.1: Use PAYMENT_QUEUE_URL from environment
    
    Args:
        event: API Gateway proxy event containing payment request
        context: Lambda context object
        
    Returns:
        API Gateway proxy response with status code and body
    """
    # Generate request ID for tracking
    request_id = context.request_id if hasattr(context, "request_id") else str(uuid.uuid4())
    
    # Log request start (Requirement 7.1)
    start_time = log_request_start(logger, request_id)
    
    try:
        # Parse request body
        body = _parse_request_body(event)
        if isinstance(body, dict) and "statusCode" in body:
            # Error response from parsing
            log_request_complete(logger, request_id, start_time, "error")
            return sanitize_response(body)
        
        # Create and validate PaymentRequest
        payment_request, validation_error = _validate_payment_request(body)
        if validation_error:
            log_request_complete(logger, request_id, start_time, "validation_error")
            return sanitize_response(validation_error)
        
        # Generate transaction ID
        transaction_id = str(uuid.uuid4())
        
        # Queue message to SQS
        queue_error = _queue_payment_request(transaction_id, payment_request)
        if queue_error:
            log_request_complete(logger, request_id, start_time, "queue_error")
            return sanitize_response(queue_error)
        
        # Return success response (Requirement 1.4)
        response = format_success_response(
            status_code=202,
            body={
                "transaction_id": transaction_id,
                "status": "QUEUED",
                "message": "Payment request accepted for processing",
            }
        )
        
        log_request_complete(logger, request_id, start_time, "success")
        return sanitize_response(response)
        
    except Exception as e:
        # Log error with full context (Requirement 7.3)
        log_error(logger, request_id, e)
        log_request_complete(logger, request_id, start_time, "error")
        return sanitize_response(format_internal_error())


def _parse_request_body(event: dict) -> dict | dict[str, Any]:
    """
    Parse the request body from API Gateway event.
    
    Args:
        event: API Gateway proxy event
        
    Returns:
        Parsed body dictionary or error response
    """
    try:
        body_str = event.get("body", "{}")
        if isinstance(body_str, str):
            return json.loads(body_str)
        return body_str
    except json.JSONDecodeError:
        return format_error_response(
            status_code=400,
            error_code="INVALID_JSON",
            message="Request body must be valid JSON",
        )


def _validate_payment_request(body: dict) -> tuple[PaymentRequest | None, dict | None]:
    """
    Create and validate a PaymentRequest.
    
    Args:
        body: Parsed request body
        
    Returns:
        Tuple of (PaymentRequest, error_response)
        If validation succeeds: (PaymentRequest, None)
        If validation fails: (None, error_response)
    """
    try:
        # Validate required fields are present
        required_fields = ["amount", "currency", "customer_email"]
        missing_fields = [field for field in required_fields if field not in body]
        
        if missing_fields:
            return None, format_error_response(
                status_code=400,
                error_code="MISSING_REQUIRED_FIELDS",
                message=f"Missing required fields: {', '.join(missing_fields)}",
                details={"missing_fields": missing_fields},
            )
        
        # Convert amount to Decimal
        from decimal import Decimal, InvalidOperation
        try:
            amount = Decimal(str(body["amount"]))
        except (InvalidOperation, ValueError):
            return None, format_error_response(
                status_code=400,
                error_code="INVALID_AMOUNT",
                message="Amount must be a valid number",
                details={"field": "amount"},
            )
        
        # Create PaymentRequest from body
        payment_request = PaymentRequest(
            amount=amount,
            currency=body["currency"],
            customer_email=body["customer_email"],
            description=body.get("description"),
            metadata=body.get("metadata"),
        )
        
        # Validate the request (Requirement 1.2, 3.1, 3.2, 3.3)
        validation_errors = payment_request.validate()
        
        if validation_errors:
            # Return first validation error
            first_error = validation_errors[0]
            return None, format_validation_error(
                field="payment_request",
                error=first_error,
            )
        
        return payment_request, None
        
    except (TypeError, ValueError) as e:
        return None, format_error_response(
            status_code=400,
            error_code="INVALID_REQUEST",
            message="Invalid request structure",
            details={"error": str(e)},
        )


def _queue_payment_request(transaction_id: str, payment_request: PaymentRequest) -> dict | None:
    """
    Queue the payment request to SQS.
    
    Args:
        transaction_id: Generated transaction ID
        payment_request: Validated payment request
        
    Returns:
        Error response if queuing fails, None on success
    """
    try:
        # Prepare message body
        message_body = {
            "transaction_id": transaction_id,
            "amount": str(payment_request.amount),
            "currency": payment_request.currency,
            "customer_email": payment_request.customer_email,
            "description": payment_request.description,
            "metadata": payment_request.metadata,
        }
        
        # Send message to SQS (Requirement 1.3)
        sqs_client.send_message(
            QueueUrl=PAYMENT_QUEUE_URL,
            MessageBody=json.dumps(message_body),
        )
        
        return None
        
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        logger.error(f"SQS error: {error_code} - {str(e)}")
        
        # Return service unavailable (Requirement 9.1)
        return format_service_unavailable_error("Payment Queue")
    except Exception as e:
        logger.error(f"Unexpected error queuing message: {str(e)}")
        return format_internal_error()

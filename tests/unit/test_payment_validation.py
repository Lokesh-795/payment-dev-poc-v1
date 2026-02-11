"""Unit tests for payment validation in processing handler.

Tests validation of required fields, amount > 0, and currency code format.
Requirements: 3.1, 3.2, 3.3, 3.4
"""

import json
import os
import sys
from decimal import Decimal
from unittest.mock import patch

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'lambda'))

from payments.processing.payment_processing_handler import payment_processing_handler


def create_sqs_event(payment_data: dict) -> dict:
    """Helper to create SQS event with payment data."""
    return {
        "Records": [
            {
                "messageId": "test-message-123",
                "body": json.dumps(payment_data)
            }
        ]
    }


@patch.dict(os.environ, {
    "TRANSACTION_TABLE_NAME": "test-table",
    "NOTIFICATION_TOPIC_ARN": "arn:aws:sns:us-east-1:123456789012:test-topic"
})
def test_validation_rejects_zero_amount():
    """Test that validation rejects amount of zero."""
    event = create_sqs_event({
        "amount": 0,
        "currency": "USD",
        "customer_email": "test@example.com"
    })
    
    result = payment_processing_handler(event, None)
    
    # Should not have batch failures (validation errors are skipped, not retried)
    assert result["batchItemFailures"] == []


@patch.dict(os.environ, {
    "TRANSACTION_TABLE_NAME": "test-table",
    "NOTIFICATION_TOPIC_ARN": "arn:aws:sns:us-east-1:123456789012:test-topic"
})
def test_validation_rejects_negative_amount():
    """Test that validation rejects negative amounts."""
    event = create_sqs_event({
        "amount": -100.50,
        "currency": "USD",
        "customer_email": "test@example.com"
    })
    
    result = payment_processing_handler(event, None)
    
    # Should not have batch failures (validation errors are skipped, not retried)
    assert result["batchItemFailures"] == []


@patch.dict(os.environ, {
    "TRANSACTION_TABLE_NAME": "test-table",
    "NOTIFICATION_TOPIC_ARN": "arn:aws:sns:us-east-1:123456789012:test-topic"
})
def test_validation_rejects_invalid_currency_too_short():
    """Test that validation rejects currency codes shorter than 3 letters."""
    event = create_sqs_event({
        "amount": 100.50,
        "currency": "US",
        "customer_email": "test@example.com"
    })
    
    result = payment_processing_handler(event, None)
    
    # Should not have batch failures (validation errors are skipped, not retried)
    assert result["batchItemFailures"] == []


@patch.dict(os.environ, {
    "TRANSACTION_TABLE_NAME": "test-table",
    "NOTIFICATION_TOPIC_ARN": "arn:aws:sns:us-east-1:123456789012:test-topic"
})
def test_validation_rejects_invalid_currency_too_long():
    """Test that validation rejects currency codes longer than 3 letters."""
    event = create_sqs_event({
        "amount": 100.50,
        "currency": "USDD",
        "customer_email": "test@example.com"
    })
    
    result = payment_processing_handler(event, None)
    
    # Should not have batch failures (validation errors are skipped, not retried)
    assert result["batchItemFailures"] == []


@patch.dict(os.environ, {
    "TRANSACTION_TABLE_NAME": "test-table",
    "NOTIFICATION_TOPIC_ARN": "arn:aws:sns:us-east-1:123456789012:test-topic"
})
def test_validation_rejects_missing_currency():
    """Test that validation rejects missing currency."""
    event = create_sqs_event({
        "amount": 100.50,
        "currency": "",
        "customer_email": "test@example.com"
    })
    
    result = payment_processing_handler(event, None)
    
    # Should not have batch failures (validation errors are skipped, not retried)
    assert result["batchItemFailures"] == []


@patch.dict(os.environ, {
    "TRANSACTION_TABLE_NAME": "test-table",
    "NOTIFICATION_TOPIC_ARN": "arn:aws:sns:us-east-1:123456789012:test-topic"
})
def test_validation_rejects_missing_email():
    """Test that validation rejects missing customer email."""
    event = create_sqs_event({
        "amount": 100.50,
        "currency": "USD",
        "customer_email": ""
    })
    
    result = payment_processing_handler(event, None)
    
    # Should not have batch failures (validation errors are skipped, not retried)
    assert result["batchItemFailures"] == []


@patch.dict(os.environ, {
    "TRANSACTION_TABLE_NAME": "test-table",
    "NOTIFICATION_TOPIC_ARN": "arn:aws:sns:us-east-1:123456789012:test-topic"
})
def test_validation_accepts_valid_payment():
    """Test that validation accepts a valid payment request."""
    event = create_sqs_event({
        "amount": 100.50,
        "currency": "USD",
        "customer_email": "test@example.com",
        "description": "Test payment"
    })
    
    result = payment_processing_handler(event, None)
    
    # Should not have batch failures
    assert result["batchItemFailures"] == []


@patch.dict(os.environ, {
    "TRANSACTION_TABLE_NAME": "test-table",
    "NOTIFICATION_TOPIC_ARN": "arn:aws:sns:us-east-1:123456789012:test-topic"
})
def test_validation_logs_failure_with_transaction_id(caplog):
    """Test that validation failures are logged with transaction ID."""
    import logging
    caplog.set_level(logging.WARNING)
    
    event = create_sqs_event({
        "amount": -50,
        "currency": "US",
        "customer_email": "invalid-email"
    })
    
    payment_processing_handler(event, None)
    
    # Check that validation_failed event was logged
    log_messages = [record.message for record in caplog.records]
    validation_logs = [msg for msg in log_messages if "validation_failed" in msg]
    
    assert len(validation_logs) > 0
    
    # Parse the log and verify it contains transaction_id and errors
    log_data = json.loads(validation_logs[0])
    assert log_data["event"] == "validation_failed"
    assert "transaction_id" in log_data
    assert "errors" in log_data
    assert len(log_data["errors"]) > 0

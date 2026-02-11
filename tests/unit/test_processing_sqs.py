"""Unit tests for SQS message parsing in payment processing handler.

Tests the parsing of SQS events and extraction of payment requests.
Requirements: 2.2
"""

import json
import os
import sys
from decimal import Decimal

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'lambda'))

from payments.processing.payment_processing_handler import parse_sqs_message
from payments.models import PaymentRequest


def test_parse_valid_sqs_message():
    """Test parsing a valid SQS message with all required fields."""
    message = {
        "messageId": "test-msg-123",
        "body": json.dumps({
            "amount": "100.50",
            "currency": "USD",
            "customer_email": "test@example.com",
            "description": "Test payment",
            "metadata": {"order_id": "12345"}
        })
    }
    
    result = parse_sqs_message(message)
    
    assert result is not None
    message_id, payment_request = result
    
    assert message_id == "test-msg-123"
    assert isinstance(payment_request, PaymentRequest)
    assert payment_request.amount == Decimal("100.50")
    assert payment_request.currency == "USD"
    assert payment_request.customer_email == "test@example.com"
    assert payment_request.description == "Test payment"
    assert payment_request.metadata == {"order_id": "12345"}


def test_parse_message_without_optional_fields():
    """Test parsing a message with only required fields."""
    message = {
        "messageId": "test-msg-456",
        "body": json.dumps({
            "amount": "50.00",
            "currency": "EUR",
            "customer_email": "user@test.com"
        })
    }
    
    result = parse_sqs_message(message)
    
    assert result is not None
    message_id, payment_request = result
    
    assert message_id == "test-msg-456"
    assert payment_request.amount == Decimal("50.00")
    assert payment_request.currency == "EUR"
    assert payment_request.customer_email == "user@test.com"
    assert payment_request.description is None
    assert payment_request.metadata is None


def test_parse_message_with_missing_body():
    """Test handling of message with missing body."""
    message = {
        "messageId": "test-msg-789"
    }
    
    result = parse_sqs_message(message)
    
    assert result is None


def test_parse_message_with_invalid_json():
    """Test handling of message with invalid JSON in body."""
    message = {
        "messageId": "test-msg-invalid",
        "body": "not valid json {"
    }
    
    result = parse_sqs_message(message)
    
    assert result is None


def test_parse_message_with_missing_amount():
    """Test handling of message missing required amount field."""
    message = {
        "messageId": "test-msg-no-amount",
        "body": json.dumps({
            "currency": "USD",
            "customer_email": "test@example.com"
        })
    }
    
    result = parse_sqs_message(message)
    
    assert result is None


def test_parse_message_with_invalid_amount():
    """Test handling of message with invalid amount value."""
    message = {
        "messageId": "test-msg-bad-amount",
        "body": json.dumps({
            "amount": "not-a-number",
            "currency": "USD",
            "customer_email": "test@example.com"
        })
    }
    
    result = parse_sqs_message(message)
    
    assert result is None


def test_parse_message_with_numeric_amount():
    """Test parsing message with numeric (not string) amount."""
    message = {
        "messageId": "test-msg-numeric",
        "body": json.dumps({
            "amount": 75.25,
            "currency": "GBP",
            "customer_email": "test@example.com"
        })
    }
    
    result = parse_sqs_message(message)
    
    assert result is not None
    message_id, payment_request = result
    
    assert payment_request.amount == Decimal("75.25")


def test_parse_message_with_empty_currency():
    """Test parsing message with empty currency (validation happens later)."""
    message = {
        "messageId": "test-msg-empty-currency",
        "body": json.dumps({
            "amount": "100.00",
            "currency": "",
            "customer_email": "test@example.com"
        })
    }
    
    result = parse_sqs_message(message)
    
    # Parsing should succeed, validation will catch the empty currency
    assert result is not None
    message_id, payment_request = result
    assert payment_request.currency == ""


def test_parse_message_with_missing_currency():
    """Test parsing message with missing currency field."""
    message = {
        "messageId": "test-msg-no-currency",
        "body": json.dumps({
            "amount": "100.00",
            "customer_email": "test@example.com"
        })
    }
    
    result = parse_sqs_message(message)
    
    # Parsing should succeed with empty currency, validation will catch it
    assert result is not None
    message_id, payment_request = result
    assert payment_request.currency == ""


def test_parse_message_with_missing_email():
    """Test parsing message with missing email field."""
    message = {
        "messageId": "test-msg-no-email",
        "body": json.dumps({
            "amount": "100.00",
            "currency": "USD"
        })
    }
    
    result = parse_sqs_message(message)
    
    # Parsing should succeed with empty email, validation will catch it
    assert result is not None
    message_id, payment_request = result
    assert payment_request.customer_email == ""

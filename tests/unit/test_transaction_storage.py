"""Unit tests for DynamoDB transaction storage.

Tests the store_transaction function and related error handling.
"""

import json
import sys
import os
import pytest
from decimal import Decimal
from unittest.mock import patch, MagicMock
from botocore.exceptions import ClientError

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'lambda'))

# Mock environment variables before importing handler
with patch.dict('os.environ', {
    'TRANSACTION_TABLE_NAME': 'test-table',
    'NOTIFICATION_TOPIC_ARN': 'arn:aws:sns:us-east-1:123456789012:test-topic'
}):
    from payments.processing.payment_processing_handler import store_transaction
    from payments.models import Transaction, PaymentRequest


def test_store_transaction_success():
    """Test successful transaction storage."""
    # Create a test transaction
    payment_request = PaymentRequest(
        amount=Decimal("100.50"),
        currency="USD",
        customer_email="test@example.com",
        description="Test payment"
    )
    transaction = Transaction.from_payment_request(payment_request)
    
    # Mock DynamoDB client
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb:
        mock_dynamodb.put_item.return_value = {}
        
        # Call store_transaction
        result = store_transaction(transaction)
        
        # Verify success
        assert result is True
        
        # Verify put_item was called
        mock_dynamodb.put_item.assert_called_once()
        call_args = mock_dynamodb.put_item.call_args
        
        # Verify table name
        assert call_args[1]['TableName'] == 'test-table'
        
        # Verify item structure
        item = call_args[1]['Item']
        assert 'transaction_id' in item
        assert 'timestamp' in item
        assert 'amount' in item
        assert 'currency' in item
        assert 'customer_email' in item
        assert 'status' in item
        assert item['status']['S'] == 'COMPLETED'


def test_store_transaction_with_metadata():
    """Test transaction storage with metadata."""
    payment_request = PaymentRequest(
        amount=Decimal("50.00"),
        currency="EUR",
        customer_email="user@example.com",
        metadata={"order_id": "12345", "source": "web"}
    )
    transaction = Transaction.from_payment_request(payment_request)
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb:
        mock_dynamodb.put_item.return_value = {}
        
        result = store_transaction(transaction)
        
        assert result is True
        call_args = mock_dynamodb.put_item.call_args
        item = call_args[1]['Item']
        
        # Verify metadata is included
        assert 'metadata' in item
        assert item['metadata']['M']['order_id']['S'] == '12345'


def test_store_transaction_retryable_error():
    """Test handling of retryable DynamoDB errors."""
    payment_request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USD",
        customer_email="test@example.com"
    )
    transaction = Transaction.from_payment_request(payment_request)
    
    # Mock DynamoDB client to raise throttling error
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb:
        error_response = {
            'Error': {
                'Code': 'ProvisionedThroughputExceededException',
                'Message': 'Rate exceeded'
            }
        }
        mock_dynamodb.put_item.side_effect = ClientError(error_response, 'PutItem')
        
        # Call store_transaction
        result = store_transaction(transaction)
        
        # Should return False to signal retry
        assert result is False


def test_store_transaction_non_retryable_error():
    """Test handling of non-retryable DynamoDB errors."""
    payment_request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USD",
        customer_email="test@example.com"
    )
    transaction = Transaction.from_payment_request(payment_request)
    
    # Mock DynamoDB client to raise validation error
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb:
        error_response = {
            'Error': {
                'Code': 'ValidationException',
                'Message': 'Invalid item'
            }
        }
        mock_dynamodb.put_item.side_effect = ClientError(error_response, 'PutItem')
        
        # Call store_transaction
        result = store_transaction(transaction)
        
        # Should return True (don't retry)
        assert result is True


def test_store_transaction_service_unavailable():
    """Test handling of service unavailable error (retryable)."""
    payment_request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USD",
        customer_email="test@example.com"
    )
    transaction = Transaction.from_payment_request(payment_request)
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb:
        error_response = {
            'Error': {
                'Code': 'ServiceUnavailable',
                'Message': 'Service temporarily unavailable'
            }
        }
        mock_dynamodb.put_item.side_effect = ClientError(error_response, 'PutItem')
        
        result = store_transaction(transaction)
        
        # Should return False to signal retry
        assert result is False


def test_store_transaction_unexpected_error():
    """Test handling of unexpected errors."""
    payment_request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USD",
        customer_email="test@example.com"
    )
    transaction = Transaction.from_payment_request(payment_request)
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb:
        mock_dynamodb.put_item.side_effect = Exception("Unexpected error")
        
        result = store_transaction(transaction)
        
        # Should return True (don't retry unexpected errors)
        assert result is True

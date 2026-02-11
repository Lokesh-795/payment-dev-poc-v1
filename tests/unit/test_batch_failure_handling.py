"""Unit tests for batch failure handling with exponential backoff.

Tests verify that the processing handler correctly returns failed message IDs
for retry with exponential backoff when retryable errors occur.

Requirements: 2.4, 9.5
"""

import json
import os
import sys
import pytest
from unittest.mock import patch, MagicMock
from decimal import Decimal
from botocore.exceptions import ClientError

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'lambda'))


@pytest.fixture
def valid_sqs_event():
    """Create a valid SQS event with multiple messages."""
    return {
        "Records": [
            {
                "messageId": "msg-1",
                "body": json.dumps({
                    "amount": "100.50",
                    "currency": "USD",
                    "customer_email": "customer1@example.com",
                    "description": "Payment 1"
                })
            },
            {
                "messageId": "msg-2",
                "body": json.dumps({
                    "amount": "200.00",
                    "currency": "EUR",
                    "customer_email": "customer2@example.com",
                    "description": "Payment 2"
                })
            },
            {
                "messageId": "msg-3",
                "body": json.dumps({
                    "amount": "300.00",
                    "currency": "GBP",
                    "customer_email": "customer3@example.com",
                    "description": "Payment 3"
                })
            }
        ]
    }


@pytest.fixture
def mock_context():
    """Create a mock Lambda context."""
    context = MagicMock()
    context.function_name = "test-function"
    context.request_id = "test-request-id"
    return context


@patch.dict('os.environ', {
    'TRANSACTION_TABLE_NAME': 'test-transactions',
    'NOTIFICATION_TOPIC_ARN': 'arn:aws:sns:us-east-1:123456789012:test-topic'
})
def test_batch_failure_handling_returns_failed_message_ids(valid_sqs_event, mock_context):
    """
    Test that retryable DynamoDB errors result in failed message IDs being returned.
    
    This enables SQS to retry the failed messages with exponential backoff.
    
    Requirements: 2.4, 9.5
    """
    from payments.processing.payment_processing_handler import payment_processing_handler
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb, \
         patch('payments.processing.payment_processing_handler.sns') as mock_sns:
        
        # Configure DynamoDB to fail with throttling error for msg-2
        def put_item_side_effect(**kwargs):
            item = kwargs.get('Item', {})
            # Check if this is msg-2 by looking at the transaction data
            # (In real scenario, we'd track by message order)
            call_count = mock_dynamodb.put_item.call_count
            if call_count == 2:  # Second call (msg-2)
                error_response = {
                    'Error': {
                        'Code': 'ProvisionedThroughputExceededException',
                        'Message': 'Throughput exceeded'
                    }
                }
                raise ClientError(error_response, 'PutItem')
            return {}
        
        mock_dynamodb.put_item.side_effect = put_item_side_effect
        
        # Execute handler
        result = payment_processing_handler(valid_sqs_event, mock_context)
        
        # Verify batch item failures contains the failed message
        assert 'batchItemFailures' in result
        assert len(result['batchItemFailures']) == 1
        assert result['batchItemFailures'][0]['itemIdentifier'] == 'msg-2'
        
        # Verify successful messages were processed (2 out of 3)
        assert mock_dynamodb.put_item.call_count == 3  # All attempted
        assert mock_sns.publish.call_count == 2  # Only successful ones notified


@patch.dict('os.environ', {
    'TRANSACTION_TABLE_NAME': 'test-transactions',
    'NOTIFICATION_TOPIC_ARN': 'arn:aws:sns:us-east-1:123456789012:test-topic'
})
def test_batch_failure_handling_multiple_failures(valid_sqs_event, mock_context):
    """
    Test that multiple retryable errors result in multiple failed message IDs.
    
    Requirements: 2.4, 9.5
    """
    from payments.processing.payment_processing_handler import payment_processing_handler
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb, \
         patch('payments.processing.payment_processing_handler.sns') as mock_sns:
        
        # Configure DynamoDB to fail for msg-1 and msg-3
        def put_item_side_effect(**kwargs):
            call_count = mock_dynamodb.put_item.call_count
            if call_count in [1, 3]:  # First and third calls
                error_response = {
                    'Error': {
                        'Code': 'ThrottlingException',
                        'Message': 'Rate exceeded'
                    }
                }
                raise ClientError(error_response, 'PutItem')
            return {}
        
        mock_dynamodb.put_item.side_effect = put_item_side_effect
        
        # Execute handler
        result = payment_processing_handler(valid_sqs_event, mock_context)
        
        # Verify both failed messages are returned
        assert 'batchItemFailures' in result
        assert len(result['batchItemFailures']) == 2
        failed_ids = [item['itemIdentifier'] for item in result['batchItemFailures']]
        assert 'msg-1' in failed_ids
        assert 'msg-3' in failed_ids
        
        # Verify only successful message was notified
        assert mock_sns.publish.call_count == 1


@patch.dict('os.environ', {
    'TRANSACTION_TABLE_NAME': 'test-transactions',
    'NOTIFICATION_TOPIC_ARN': 'arn:aws:sns:us-east-1:123456789012:test-topic'
})
def test_batch_failure_handling_non_retryable_errors_not_returned(valid_sqs_event, mock_context):
    """
    Test that non-retryable errors (validation failures) are NOT returned in batch failures.
    
    These messages should be skipped and sent to DLQ after processing.
    
    Requirements: 2.4, 9.5
    """
    from payments.processing.payment_processing_handler import payment_processing_handler
    
    # Create event with invalid message (negative amount)
    invalid_event = {
        "Records": [
            {
                "messageId": "msg-invalid",
                "body": json.dumps({
                    "amount": "-50.00",  # Invalid: negative amount
                    "currency": "USD",
                    "customer_email": "customer@example.com"
                })
            },
            {
                "messageId": "msg-valid",
                "body": json.dumps({
                    "amount": "100.00",
                    "currency": "USD",
                    "customer_email": "customer@example.com"
                })
            }
        ]
    }
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb, \
         patch('payments.processing.payment_processing_handler.sns') as mock_sns:
        
        mock_dynamodb.put_item.return_value = {}
        
        # Execute handler
        result = payment_processing_handler(invalid_event, mock_context)
        
        # Verify invalid message is NOT in batch failures (validation errors are non-retryable)
        assert 'batchItemFailures' in result
        assert len(result['batchItemFailures']) == 0
        
        # Verify only valid message was stored and notified
        assert mock_dynamodb.put_item.call_count == 1
        assert mock_sns.publish.call_count == 1


@patch.dict('os.environ', {
    'TRANSACTION_TABLE_NAME': 'test-transactions',
    'NOTIFICATION_TOPIC_ARN': 'arn:aws:sns:us-east-1:123456789012:test-topic'
})
def test_batch_failure_handling_all_success(valid_sqs_event, mock_context):
    """
    Test that successful processing returns empty batch failures.
    
    Requirements: 2.4
    """
    from payments.processing.payment_processing_handler import payment_processing_handler
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb, \
         patch('payments.processing.payment_processing_handler.sns') as mock_sns:
        
        mock_dynamodb.put_item.return_value = {}
        
        # Execute handler
        result = payment_processing_handler(valid_sqs_event, mock_context)
        
        # Verify no batch failures
        assert 'batchItemFailures' in result
        assert len(result['batchItemFailures']) == 0
        
        # Verify all messages were processed
        assert mock_dynamodb.put_item.call_count == 3
        assert mock_sns.publish.call_count == 3


@patch.dict('os.environ', {
    'TRANSACTION_TABLE_NAME': 'test-transactions',
    'NOTIFICATION_TOPIC_ARN': 'arn:aws:sns:us-east-1:123456789012:test-topic'
})
def test_exponential_backoff_configuration_documented():
    """
    Test that exponential backoff configuration is properly documented.
    
    This test verifies the handler documentation includes the backoff strategy.
    
    Requirements: 9.5
    """
    from payments.processing.payment_processing_handler import payment_processing_handler
    
    # Verify docstring contains exponential backoff information
    docstring = payment_processing_handler.__doc__
    assert 'exponential backoff' in docstring.lower()
    assert '1s initial' in docstring.lower() or '1 second' in docstring.lower()
    assert '60s max' in docstring.lower() or '60 seconds' in docstring.lower()
    assert '2x multiplier' in docstring.lower() or 'multiplier: 2' in docstring.lower()
    assert '3 max attempts' in docstring.lower() or 'maximum attempts: 3' in docstring.lower()

"""Integration tests for payment processing handler with DynamoDB storage.

Tests the complete flow from SQS message to DynamoDB storage.
"""

import json
import sys
import os
from decimal import Decimal
from unittest.mock import patch, MagicMock

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'lambda'))

# Mock environment variables before importing handler
with patch.dict('os.environ', {
    'TRANSACTION_TABLE_NAME': 'test-transactions',
    'NOTIFICATION_TOPIC_ARN': 'arn:aws:sns:us-east-1:123456789012:test-topic'
}):
    from payments.processing.payment_processing_handler import payment_processing_handler


def test_handler_stores_valid_transaction():
    """Test that handler successfully stores a valid transaction."""
    # Create SQS event with valid payment request
    event = {
        "Records": [
            {
                "messageId": "msg-123",
                "body": json.dumps({
                    "amount": "100.50",
                    "currency": "USD",
                    "customer_email": "test@example.com",
                    "description": "Test payment"
                })
            }
        ]
    }
    
    # Mock DynamoDB and SNS clients
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb, \
         patch('payments.processing.payment_processing_handler.sns') as mock_sns:
        mock_dynamodb.put_item.return_value = {}
        mock_sns.publish.return_value = {}
        
        # Call handler
        result = payment_processing_handler(event, None)
        
        # Verify no batch failures
        assert result == {"batchItemFailures": []}
        
        # Verify DynamoDB was called
        mock_dynamodb.put_item.assert_called_once()
        
        # Verify stored item has correct status
        call_args = mock_dynamodb.put_item.call_args
        item = call_args[1]['Item']
        assert item['status']['S'] == 'COMPLETED'
        assert item['amount']['S'] == '100.50'
        assert item['currency']['S'] == 'USD'
        
        # Verify SNS notification was published (Requirement 5.1)
        mock_sns.publish.assert_called_once()


def test_handler_retries_on_dynamodb_throttling():
    """Test that handler signals retry on DynamoDB throttling."""
    from botocore.exceptions import ClientError
    
    event = {
        "Records": [
            {
                "messageId": "msg-456",
                "body": json.dumps({
                    "amount": "50.00",
                    "currency": "EUR",
                    "customer_email": "user@example.com"
                })
            }
        ]
    }
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb, \
         patch('payments.processing.payment_processing_handler.sns') as mock_sns:
        error_response = {
            'Error': {
                'Code': 'ProvisionedThroughputExceededException',
                'Message': 'Rate exceeded'
            }
        }
        mock_dynamodb.put_item.side_effect = ClientError(error_response, 'PutItem')
        
        # Call handler
        result = payment_processing_handler(event, None)
        
        # Verify batch failure returned for retry
        assert len(result["batchItemFailures"]) == 1
        assert result["batchItemFailures"][0]["itemIdentifier"] == "msg-456"
        
        # Verify SNS was NOT called (storage failed)
        mock_sns.publish.assert_not_called()


def test_handler_skips_invalid_messages():
    """Test that handler skips invalid messages without retry."""
    event = {
        "Records": [
            {
                "messageId": "msg-789",
                "body": json.dumps({
                    "amount": "-10.00",  # Invalid: negative amount
                    "currency": "USD",
                    "customer_email": "test@example.com"
                })
            }
        ]
    }
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb:
        # Call handler
        result = payment_processing_handler(event, None)
        
        # Verify no batch failures (invalid messages are skipped)
        assert result == {"batchItemFailures": []}
        
        # Verify DynamoDB was NOT called
        mock_dynamodb.put_item.assert_not_called()


def test_handler_processes_multiple_messages():
    """Test that handler processes multiple messages in batch."""
    event = {
        "Records": [
            {
                "messageId": "msg-1",
                "body": json.dumps({
                    "amount": "100.00",
                    "currency": "USD",
                    "customer_email": "user1@example.com"
                })
            },
            {
                "messageId": "msg-2",
                "body": json.dumps({
                    "amount": "200.00",
                    "currency": "EUR",
                    "customer_email": "user2@example.com"
                })
            }
        ]
    }
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb, \
         patch('payments.processing.payment_processing_handler.sns') as mock_sns:
        mock_dynamodb.put_item.return_value = {}
        mock_sns.publish.return_value = {}
        
        # Call handler
        result = payment_processing_handler(event, None)
        
        # Verify no batch failures
        assert result == {"batchItemFailures": []}
        
        # Verify DynamoDB was called twice
        assert mock_dynamodb.put_item.call_count == 2
        
        # Verify SNS was called twice (once per successful storage)
        assert mock_sns.publish.call_count == 2


def test_handler_partial_batch_failure():
    """Test that handler handles partial batch failures correctly."""
    from botocore.exceptions import ClientError
    
    event = {
        "Records": [
            {
                "messageId": "msg-success",
                "body": json.dumps({
                    "amount": "100.00",
                    "currency": "USD",
                    "customer_email": "success@example.com"
                })
            },
            {
                "messageId": "msg-fail",
                "body": json.dumps({
                    "amount": "200.00",
                    "currency": "EUR",
                    "customer_email": "fail@example.com"
                })
            }
        ]
    }
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb, \
         patch('payments.processing.payment_processing_handler.sns') as mock_sns:
        # First call succeeds, second call fails with throttling
        error_response = {
            'Error': {
                'Code': 'ThrottlingException',
                'Message': 'Rate exceeded'
            }
        }
        mock_dynamodb.put_item.side_effect = [
            {},  # Success
            ClientError(error_response, 'PutItem')  # Failure
        ]
        mock_sns.publish.return_value = {}
        
        # Call handler
        result = payment_processing_handler(event, None)
        
        # Verify only failed message in batch failures
        assert len(result["batchItemFailures"]) == 1
        assert result["batchItemFailures"][0]["itemIdentifier"] == "msg-fail"


def test_handler_continues_on_sns_failure():
    """Test that handler continues processing when SNS notification fails.
    
    Requirement 5.4: When notification publishing fails, log error but continue
    Requirement 9.3: SNS unavailability should not stop processing
    """
    from botocore.exceptions import ClientError
    
    event = {
        "Records": [
            {
                "messageId": "msg-sns-fail",
                "body": json.dumps({
                    "amount": "150.00",
                    "currency": "GBP",
                    "customer_email": "test@example.com"
                })
            }
        ]
    }
    
    with patch('payments.processing.payment_processing_handler.dynamodb') as mock_dynamodb, \
         patch('payments.processing.payment_processing_handler.sns') as mock_sns:
        mock_dynamodb.put_item.return_value = {}
        
        # SNS fails but processing should continue
        error_response = {
            'Error': {
                'Code': 'ServiceUnavailable',
                'Message': 'SNS unavailable'
            }
        }
        mock_sns.publish.side_effect = ClientError(error_response, 'Publish')
        
        # Call handler
        result = payment_processing_handler(event, None)
        
        # Verify no batch failures (SNS failure doesn't cause retry)
        assert result == {"batchItemFailures": []}
        
        # Verify DynamoDB was still called successfully
        mock_dynamodb.put_item.assert_called_once()
        
        # Verify SNS was attempted
        mock_sns.publish.assert_called_once()


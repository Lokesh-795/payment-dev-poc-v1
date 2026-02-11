"""Unit tests for SNS notification publishing in payment processing handler.

Requirements: 5.1, 5.2, 5.4, 9.3
"""

import json
import os
import sys
import unittest
from decimal import Decimal
from unittest.mock import patch, MagicMock
from botocore.exceptions import ClientError

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'lambda'))

# Mock environment variables before importing handler
with patch.dict('os.environ', {
    'TRANSACTION_TABLE_NAME': 'test-transactions',
    'NOTIFICATION_TOPIC_ARN': 'arn:aws:sns:us-east-1:123456789012:test-topic'
}):
    from payments.processing import payment_processing_handler
    from payments.models import Transaction


class TestNotificationPublishing(unittest.TestCase):
    """Test SNS notification publishing functionality."""
    
    def test_publish_notification_success(self):
        """Test successful SNS notification publishing.
        
        Requirement 5.1: Notification should be published after successful storage
        Requirement 5.2: Notification should include transaction ID and status
        """
        # Create test transaction
        transaction = Transaction(
            transaction_id="test-txn-123",
            timestamp="2024-01-15T10:30:00Z",
            amount=Decimal("100.50"),
            currency="USD",
            customer_email="test@example.com",
            status="COMPLETED",
            processing_timestamp="2024-01-15T10:30:00Z",
            date="2024-01-15",
            description="Test payment"
        )
        
        # Mock SNS client
        with patch.object(payment_processing_handler, 'sns') as mock_sns:
            mock_sns.publish = MagicMock()
            
            # Call publish_notification
            payment_processing_handler.publish_notification(transaction)
            
            # Verify SNS publish was called
            mock_sns.publish.assert_called_once()
            
            # Verify message content
            call_args = mock_sns.publish.call_args
            
            # Verify TopicArn is present (value depends on environment)
            self.assertIn('TopicArn', call_args[1])
            
            # Parse and verify message
            message = json.loads(call_args[1]['Message'])
            self.assertEqual(message['transaction_id'], 'test-txn-123')
            self.assertEqual(message['status'], 'COMPLETED')
            self.assertEqual(message['amount'], 100.50)
            self.assertEqual(message['currency'], 'USD')
            self.assertEqual(message['timestamp'], '2024-01-15T10:30:00Z')
    
    def test_publish_notification_sns_error_graceful(self):
        """Test graceful handling of SNS errors.
        
        Requirement 5.4: When notification publishing fails, log error but continue
        Requirement 9.3: SNS unavailability should not stop processing
        """
        # Create test transaction
        transaction = Transaction(
            transaction_id="test-txn-456",
            timestamp="2024-01-15T10:30:00Z",
            amount=Decimal("200.00"),
            currency="EUR",
            customer_email="test@example.com",
            status="COMPLETED",
            processing_timestamp="2024-01-15T10:30:00Z",
            date="2024-01-15"
        )
        
        # Mock SNS client to raise error
        with patch.object(payment_processing_handler, 'sns') as mock_sns:
            mock_sns.publish.side_effect = ClientError(
                {'Error': {'Code': 'ServiceUnavailable', 'Message': 'SNS unavailable'}},
                'Publish'
            )
            
            # Call publish_notification - should not raise exception
            try:
                payment_processing_handler.publish_notification(transaction)
            except Exception as e:
                self.fail(f"publish_notification raised exception: {e}")
    
    def test_publish_notification_unexpected_error_graceful(self):
        """Test graceful handling of unexpected errors.
        
        Requirement 5.4: When notification publishing fails, log error but continue
        """
        # Create test transaction
        transaction = Transaction(
            transaction_id="test-txn-789",
            timestamp="2024-01-15T10:30:00Z",
            amount=Decimal("300.00"),
            currency="GBP",
            customer_email="test@example.com",
            status="COMPLETED",
            processing_timestamp="2024-01-15T10:30:00Z",
            date="2024-01-15"
        )
        
        # Mock SNS client to raise unexpected error
        with patch.object(payment_processing_handler, 'sns') as mock_sns:
            mock_sns.publish.side_effect = Exception("Unexpected error")
            
            # Call publish_notification - should not raise exception
            try:
                payment_processing_handler.publish_notification(transaction)
            except Exception as e:
                self.fail(f"publish_notification raised exception: {e}")


if __name__ == '__main__':
    unittest.main()

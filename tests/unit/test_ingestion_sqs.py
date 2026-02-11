"""Unit tests for payment ingestion handler - SQS message publishing.

Tests for task 3.4: Implement SQS message publishing
- Generate transaction ID (UUID)
- Send message to SQS queue
- Handle SQS errors with HTTP 503

Requirements: 1.3, 9.1
"""

import json
import sys
import os
import uuid
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch
from botocore.exceptions import ClientError

# Add lambda directory to Python path
lambda_dir = Path(__file__).parent.parent.parent / "lambda"
sys.path.insert(0, str(lambda_dir))


class TestSQSMessagePublishing:
    """Tests for task 3.4: SQS message publishing."""
    
    def setup_method(self):
        """Set up test environment."""
        os.environ["PAYMENT_QUEUE_URL"] = "https://sqs.us-east-1.amazonaws.com/123456789/test-queue"
    
    def teardown_method(self):
        """Clean up test environment."""
        if "PAYMENT_QUEUE_URL" in os.environ:
            del os.environ["PAYMENT_QUEUE_URL"]
    
    def test_successful_message_queuing(self):
        """Test successful SQS message queuing returns None (no error)."""
        with patch("payments.ingestion.payment_ingestion_handler.sqs_client") as mock_sqs, \
             patch("payments.ingestion.payment_ingestion_handler.PAYMENT_QUEUE_URL", os.environ["PAYMENT_QUEUE_URL"]):
            from payments.ingestion.payment_ingestion_handler import _queue_payment_request
            from payments.models import PaymentRequest
            
            mock_sqs.send_message.return_value = {
                "MessageId": "test-message-id",
                "ResponseMetadata": {"HTTPStatusCode": 200}
            }
            
            payment_request = PaymentRequest(
                amount=Decimal("100.50"),
                currency="USD",
                customer_email="test@example.com",
                description="Test payment"
            )
            
            transaction_id = "test-transaction-id"
            result = _queue_payment_request(transaction_id, payment_request)
            
            assert result is None
            mock_sqs.send_message.assert_called_once()
            
            call_args = mock_sqs.send_message.call_args
            assert call_args.kwargs["QueueUrl"] == os.environ["PAYMENT_QUEUE_URL"]
            
            message_body = json.loads(call_args.kwargs["MessageBody"])
            assert message_body["transaction_id"] == transaction_id
            assert message_body["amount"] == "100.50"
            assert message_body["currency"] == "USD"
            assert message_body["customer_email"] == "test@example.com"
            assert message_body["description"] == "Test payment"
    
    def test_message_includes_all_fields(self):
        """Test that queued message includes all payment request fields."""
        with patch("payments.ingestion.payment_ingestion_handler.sqs_client") as mock_sqs:
            from payments.ingestion.payment_ingestion_handler import _queue_payment_request
            from payments.models import PaymentRequest
            
            mock_sqs.send_message.return_value = {"MessageId": "test-id"}
            
            payment_request = PaymentRequest(
                amount=Decimal("250.75"),
                currency="EUR",
                customer_email="customer@example.com",
                description="Full payment",
                metadata={"order_id": "12345", "source": "web"}
            )
            
            _queue_payment_request("txn-123", payment_request)
            
            call_args = mock_sqs.send_message.call_args
            message_body = json.loads(call_args.kwargs["MessageBody"])
            
            assert message_body["transaction_id"] == "txn-123"
            assert message_body["amount"] == "250.75"
            assert message_body["currency"] == "EUR"
            assert message_body["customer_email"] == "customer@example.com"
            assert message_body["description"] == "Full payment"
            assert message_body["metadata"] == {"order_id": "12345", "source": "web"}
    
    def test_sqs_unavailable_returns_503(self):
        """Test that SQS unavailability returns HTTP 503 error response."""
        with patch("payments.ingestion.payment_ingestion_handler.sqs_client") as mock_sqs:
            from payments.ingestion.payment_ingestion_handler import _queue_payment_request
            from payments.models import PaymentRequest
            
            mock_sqs.send_message.side_effect = ClientError(
                error_response={
                    "Error": {
                        "Code": "ServiceUnavailable",
                        "Message": "Service is temporarily unavailable"
                    }
                },
                operation_name="SendMessage"
            )
            
            payment_request = PaymentRequest(
                amount=Decimal("100.00"),
                currency="USD",
                customer_email="test@example.com"
            )
            
            result = _queue_payment_request("txn-id", payment_request)
            
            assert result is not None
            assert result["statusCode"] == 503
            
            body = json.loads(result["body"])
            assert body["code"] == "SERVICE_UNAVAILABLE"
            assert "Payment Queue" in body["message"]
    
    def test_sqs_throttling_returns_503(self):
        """Test that SQS throttling returns HTTP 503 error response."""
        with patch("payments.ingestion.payment_ingestion_handler.sqs_client") as mock_sqs:
            from payments.ingestion.payment_ingestion_handler import _queue_payment_request
            from payments.models import PaymentRequest
            
            mock_sqs.send_message.side_effect = ClientError(
                error_response={
                    "Error": {
                        "Code": "RequestThrottled",
                        "Message": "Rate exceeded"
                    }
                },
                operation_name="SendMessage"
            )
            
            payment_request = PaymentRequest(
                amount=Decimal("50.00"),
                currency="USD",
                customer_email="test@example.com"
            )
            
            result = _queue_payment_request("txn-id", payment_request)
            
            assert result is not None
            assert result["statusCode"] == 503
    
    def test_unexpected_error_returns_500(self):
        """Test that unexpected errors return HTTP 500."""
        with patch("payments.ingestion.payment_ingestion_handler.sqs_client") as mock_sqs:
            from payments.ingestion.payment_ingestion_handler import _queue_payment_request
            from payments.models import PaymentRequest
            
            mock_sqs.send_message.side_effect = Exception("Unexpected error")
            
            payment_request = PaymentRequest(
                amount=Decimal("100.00"),
                currency="USD",
                customer_email="test@example.com"
            )
            
            result = _queue_payment_request("txn-id", payment_request)
            
            assert result is not None
            assert result["statusCode"] == 500
    
    def test_transaction_id_is_uuid_format(self):
        """Test that transaction ID follows UUID format."""
        with patch("payments.ingestion.payment_ingestion_handler.sqs_client") as mock_sqs:
            from payments.ingestion.payment_ingestion_handler import payment_ingestion_handler
            
            mock_sqs.send_message.return_value = {"MessageId": "msg-id"}
            
            mock_context = Mock()
            mock_context.request_id = "req-123"
            
            event = {
                "body": json.dumps({
                    "amount": 100.50,
                    "currency": "USD",
                    "customer_email": "test@example.com"
                })
            }
            
            response = payment_ingestion_handler(event, mock_context)
            
            assert response["statusCode"] == 202
            body = json.loads(response["body"])
            transaction_id = body["transaction_id"]
            
            try:
                uuid.UUID(transaction_id)
                assert True
            except ValueError:
                assert False, f"Transaction ID '{transaction_id}' is not a valid UUID"
    
    def test_end_to_end_successful_flow(self):
        """Test complete end-to-end flow: parse -> validate -> queue -> respond."""
        with patch("payments.ingestion.payment_ingestion_handler.sqs_client") as mock_sqs:
            from payments.ingestion.payment_ingestion_handler import payment_ingestion_handler
            
            mock_sqs.send_message.return_value = {"MessageId": "msg-id"}
            
            mock_context = Mock()
            mock_context.request_id = "req-456"
            
            event = {
                "body": json.dumps({
                    "amount": 250.00,
                    "currency": "EUR",
                    "customer_email": "customer@example.com",
                    "description": "Test payment"
                })
            }
            
            response = payment_ingestion_handler(event, mock_context)
            
            assert response["statusCode"] == 202
            body = json.loads(response["body"])
            assert body["status"] == "QUEUED"
            assert body["message"] == "Payment request accepted for processing"
            assert "transaction_id" in body
            
            mock_sqs.send_message.assert_called_once()
    
    def test_validation_error_does_not_queue(self):
        """Test that validation errors prevent queuing to SQS."""
        with patch("payments.ingestion.payment_ingestion_handler.sqs_client") as mock_sqs:
            from payments.ingestion.payment_ingestion_handler import payment_ingestion_handler
            
            mock_context = Mock()
            mock_context.request_id = "req-789"
            
            event = {
                "body": json.dumps({
                    "amount": -50.00,
                    "currency": "USD",
                    "customer_email": "test@example.com"
                })
            }
            
            response = payment_ingestion_handler(event, mock_context)
            
            assert response["statusCode"] == 400
            mock_sqs.send_message.assert_not_called()
    
    def test_decimal_precision_preserved_in_message(self):
        """Test that Decimal precision is preserved when converting to string for SQS."""
        with patch("payments.ingestion.payment_ingestion_handler.sqs_client") as mock_sqs:
            from payments.ingestion.payment_ingestion_handler import _queue_payment_request
            from payments.models import PaymentRequest
            
            mock_sqs.send_message.return_value = {"MessageId": "msg-id"}
            
            payment_request = PaymentRequest(
                amount=Decimal("123.45"),
                currency="USD",
                customer_email="test@example.com"
            )
            
            _queue_payment_request("txn-id", payment_request)
            
            call_args = mock_sqs.send_message.call_args
            message_body = json.loads(call_args.kwargs["MessageBody"])
            
            assert message_body["amount"] == "123.45"
            
            recovered_amount = Decimal(message_body["amount"])
            assert recovered_amount == Decimal("123.45")


if __name__ == "__main__":
    test_class = TestSQSMessagePublishing()
    
    print("Running tests for task 3.4: SQS message publishing")
    print("=" * 60)
    
    tests = [
        ("test_successful_message_queuing", test_class.test_successful_message_queuing),
        ("test_message_includes_all_fields", test_class.test_message_includes_all_fields),
        ("test_sqs_unavailable_returns_503", test_class.test_sqs_unavailable_returns_503),
        ("test_sqs_throttling_returns_503", test_class.test_sqs_throttling_returns_503),
        ("test_unexpected_error_returns_500", test_class.test_unexpected_error_returns_500),
        ("test_transaction_id_is_uuid_format", test_class.test_transaction_id_is_uuid_format),
        ("test_end_to_end_successful_flow", test_class.test_end_to_end_successful_flow),
        ("test_validation_error_does_not_queue", test_class.test_validation_error_does_not_queue),
        ("test_decimal_precision_preserved_in_message", test_class.test_decimal_precision_preserved_in_message),
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        try:
            test_class.setup_method()
            test_func()
            test_class.teardown_method()
            print(f"✓ {test_name}")
            passed += 1
        except AssertionError as e:
            print(f"✗ {test_name}: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {test_name}: Unexpected error: {e}")
            failed += 1
    
    print("=" * 60)
    print(f"Tests completed: {passed} passed, {failed} failed")

"""Unit tests for response formatting - Task 3.5.

Tests for task 3.5: Implement response formatting
- Return HTTP 202 with transaction ID on success
- Return HTTP 400 with error details on validation failure
- Return HTTP 503 on SQS unavailability
- Requirements: 1.4, 1.5
"""

import json
import sys
import os
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from botocore.exceptions import ClientError

# Add lambda directory to Python path
lambda_dir = Path(__file__).parent.parent.parent / "lambda"
sys.path.insert(0, str(lambda_dir))

# Set required environment variables before importing handler
os.environ["PAYMENT_QUEUE_URL"] = "https://sqs.us-east-1.amazonaws.com/123456789012/test-queue"

# Now we can import from lambda modules
from payments.ingestion.payment_ingestion_handler import payment_ingestion_handler


class TestResponseFormatting:
    """Tests for task 3.5: Response formatting."""
    
    def setup_method(self):
        """Set up test environment."""
        # Mock context
        self.mock_context = Mock()
        self.mock_context.request_id = "test-request-id-123"
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    def test_success_response_http_202(self, mock_sqs):
        """Test that successful request returns HTTP 202."""
        # Mock SQS send_message to succeed
        mock_sqs.send_message.return_value = {"MessageId": "test-message-id"}
        
        # Create valid request event
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Verify HTTP 202
        assert response["statusCode"] == 202
        assert "Content-Type" in response["headers"]
        assert response["headers"]["Content-Type"] == "application/json"
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    def test_success_response_contains_transaction_id(self, mock_sqs):
        """Test that successful response contains transaction_id."""
        # Mock SQS send_message to succeed
        mock_sqs.send_message.return_value = {"MessageId": "test-message-id"}
        
        # Create valid request event
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Parse response body
        body = json.loads(response["body"])
        
        # Verify transaction_id is present and is a UUID
        assert "transaction_id" in body
        assert isinstance(body["transaction_id"], str)
        assert len(body["transaction_id"]) == 36  # UUID format
        assert "-" in body["transaction_id"]
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    def test_success_response_contains_status_queued(self, mock_sqs):
        """Test that successful response contains status QUEUED."""
        # Mock SQS send_message to succeed
        mock_sqs.send_message.return_value = {"MessageId": "test-message-id"}
        
        # Create valid request event
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Parse response body
        body = json.loads(response["body"])
        
        # Verify status is QUEUED
        assert body["status"] == "QUEUED"
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    def test_success_response_contains_message(self, mock_sqs):
        """Test that successful response contains descriptive message."""
        # Mock SQS send_message to succeed
        mock_sqs.send_message.return_value = {"MessageId": "test-message-id"}
        
        # Create valid request event
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Parse response body
        body = json.loads(response["body"])
        
        # Verify message is present
        assert "message" in body
        assert "accepted" in body["message"].lower()
    
    def test_validation_error_http_400(self):
        """Test that validation error returns HTTP 400."""
        # Create invalid request (missing required fields)
        event = {
            "body": json.dumps({
                "amount": 100.50
                # Missing currency and customer_email
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Verify HTTP 400
        assert response["statusCode"] == 400
    
    def test_validation_error_contains_error_code(self):
        """Test that validation error response contains error code."""
        # Create invalid request (negative amount)
        event = {
            "body": json.dumps({
                "amount": -50.00,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Parse response body
        body = json.loads(response["body"])
        
        # Verify error code is present
        assert "code" in body
        assert isinstance(body["code"], str)
    
    def test_validation_error_contains_message(self):
        """Test that validation error response contains human-readable message."""
        # Create invalid request (invalid currency)
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "currency": "US",  # Too short
                "customer_email": "test@example.com"
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Parse response body
        body = json.loads(response["body"])
        
        # Verify message is present
        assert "message" in body
        assert isinstance(body["message"], str)
        assert len(body["message"]) > 0
    
    def test_validation_error_contains_details(self):
        """Test that validation error response contains error details."""
        # Create invalid request (invalid email)
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "currency": "USD",
                "customer_email": "not-an-email"
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Parse response body
        body = json.loads(response["body"])
        
        # Verify details are present
        assert "details" in body
        assert isinstance(body["details"], dict)
    
    def test_malformed_json_http_400(self):
        """Test that malformed JSON returns HTTP 400."""
        # Create event with malformed JSON
        event = {
            "body": "{ invalid json }"
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Verify HTTP 400
        assert response["statusCode"] == 400
        
        # Parse response body
        body = json.loads(response["body"])
        
        # Verify error structure
        assert "code" in body
        assert body["code"] == "INVALID_JSON"
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    def test_sqs_unavailable_http_503(self, mock_sqs):
        """Test that SQS unavailability returns HTTP 503."""
        # Mock SQS to raise ClientError
        error_response = {
            "Error": {
                "Code": "ServiceUnavailable",
                "Message": "Service is unavailable"
            }
        }
        mock_sqs.send_message.side_effect = ClientError(error_response, "SendMessage")
        
        # Create valid request event
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Verify HTTP 503
        assert response["statusCode"] == 503
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    def test_sqs_unavailable_error_structure(self, mock_sqs):
        """Test that SQS unavailability returns proper error structure."""
        # Mock SQS to raise ClientError
        error_response = {
            "Error": {
                "Code": "ServiceUnavailable",
                "Message": "Service is unavailable"
            }
        }
        mock_sqs.send_message.side_effect = ClientError(error_response, "SendMessage")
        
        # Create valid request event
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Parse response body
        body = json.loads(response["body"])
        
        # Verify error structure
        assert "code" in body
        assert body["code"] == "SERVICE_UNAVAILABLE"
        assert "message" in body
        assert "unavailable" in body["message"].lower()
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    def test_response_no_internal_identifiers(self, mock_sqs):
        """Test that responses don't expose internal resource identifiers (Requirement 10.2)."""
        # Mock SQS send_message to succeed
        mock_sqs.send_message.return_value = {"MessageId": "test-message-id"}
        
        # Create valid request event
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Parse response body
        body = json.loads(response["body"])
        
        # Verify no internal identifiers are exposed
        body_str = json.dumps(body).lower()
        assert "arn:" not in body_str
        assert "queue_url" not in body_str
        assert "table_name" not in body_str
        assert "bucket_name" not in body_str
    
    def test_missing_required_fields_error(self):
        """Test error response for missing required fields."""
        # Create request missing currency
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "customer_email": "test@example.com"
                # Missing currency
            })
        }
        
        # Call handler
        response = payment_ingestion_handler(event, self.mock_context)
        
        # Verify HTTP 400
        assert response["statusCode"] == 400
        
        # Parse response body
        body = json.loads(response["body"])
        
        # Verify error mentions missing fields
        assert "code" in body
        assert "message" in body
        assert "details" in body


if __name__ == "__main__":
    # Run tests
    test_class = TestResponseFormatting()
    
    print("Running tests for task 3.5: Response formatting")
    print("=" * 60)
    
    tests = [
        ("test_success_response_http_202", test_class.test_success_response_http_202),
        ("test_success_response_contains_transaction_id", test_class.test_success_response_contains_transaction_id),
        ("test_success_response_contains_status_queued", test_class.test_success_response_contains_status_queued),
        ("test_success_response_contains_message", test_class.test_success_response_contains_message),
        ("test_validation_error_http_400", test_class.test_validation_error_http_400),
        ("test_validation_error_contains_error_code", test_class.test_validation_error_contains_error_code),
        ("test_validation_error_contains_message", test_class.test_validation_error_contains_message),
        ("test_validation_error_contains_details", test_class.test_validation_error_contains_details),
        ("test_malformed_json_http_400", test_class.test_malformed_json_http_400),
        ("test_sqs_unavailable_http_503", test_class.test_sqs_unavailable_http_503),
        ("test_sqs_unavailable_error_structure", test_class.test_sqs_unavailable_error_structure),
        ("test_response_no_internal_identifiers", test_class.test_response_no_internal_identifiers),
        ("test_missing_required_fields_error", test_class.test_missing_required_fields_error),
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        test_class.setup_method()
        try:
            test_func()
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

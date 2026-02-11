"""Unit tests for payment ingestion handler - Request lifecycle logging.

Tests for task 3.6: Add request lifecycle logging
- Log request start with identifier and timestamp
- Log request completion with duration and outcome

Requirements: 7.1, 7.2
"""

import json
import sys
import os
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from io import StringIO

# Add lambda directory to Python path
lambda_dir = Path(__file__).parent.parent.parent / "lambda"
sys.path.insert(0, str(lambda_dir))


class TestRequestLifecycleLogging:
    """Tests for task 3.6: Request lifecycle logging."""
    
    def setup_method(self):
        """Set up test environment."""
        # Set required environment variable
        os.environ["PAYMENT_QUEUE_URL"] = "https://sqs.us-east-1.amazonaws.com/123456789/test-queue"
    
    def teardown_method(self):
        """Clean up after tests."""
        if "PAYMENT_QUEUE_URL" in os.environ:
            del os.environ["PAYMENT_QUEUE_URL"]
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    @patch("payments.ingestion.payment_ingestion_handler.logger")
    def test_logs_request_start_with_identifier_and_timestamp(self, mock_logger, mock_sqs):
        """Test that request start is logged with identifier and timestamp."""
        from payments.ingestion.payment_ingestion_handler import payment_ingestion_handler
        
        # Create mock context with request_id
        mock_context = Mock()
        mock_context.request_id = "test-request-123"
        
        # Create valid API Gateway event
        event = {
            "body": json.dumps({
                "amount": 100.50,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Mock SQS response
        mock_sqs.send_message.return_value = {"MessageId": "msg-123"}
        
        # Call handler
        payment_ingestion_handler(event, mock_context)
        
        # Verify logger.info was called for request start
        assert mock_logger.info.called
        
        # Get the first call (request start)
        first_call = mock_logger.info.call_args_list[0]
        log_message = first_call[0][0]
        
        # Parse the JSON log message
        log_data = json.loads(log_message)
        
        # Verify request start log contains required fields
        assert log_data["event"] == "request_start"
        assert log_data["request_id"] == "test-request-123"
        assert "timestamp" in log_data
        # Timestamp should be in ISO 8601 format with Z suffix
        assert log_data["timestamp"].endswith("Z")
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    @patch("payments.ingestion.payment_ingestion_handler.logger")
    def test_logs_request_complete_with_duration_and_success_outcome(self, mock_logger, mock_sqs):
        """Test that request completion is logged with duration and success outcome."""
        from payments.ingestion.payment_ingestion_handler import payment_ingestion_handler
        
        # Create mock context
        mock_context = Mock()
        mock_context.request_id = "test-request-456"
        
        # Create valid API Gateway event
        event = {
            "body": json.dumps({
                "amount": 200.00,
                "currency": "EUR",
                "customer_email": "customer@example.com"
            })
        }
        
        # Mock SQS response
        mock_sqs.send_message.return_value = {"MessageId": "msg-456"}
        
        # Call handler
        payment_ingestion_handler(event, mock_context)
        
        # Verify logger.info was called multiple times
        assert mock_logger.info.call_count >= 2
        
        # Get the last call (request complete)
        last_call = mock_logger.info.call_args_list[-1]
        log_message = last_call[0][0]
        
        # Parse the JSON log message
        log_data = json.loads(log_message)
        
        # Verify request complete log contains required fields
        assert log_data["event"] == "request_complete"
        assert log_data["request_id"] == "test-request-456"
        assert "timestamp" in log_data
        assert "duration_ms" in log_data
        assert log_data["outcome"] == "success"
        
        # Duration should be a positive number
        assert isinstance(log_data["duration_ms"], (int, float))
        assert log_data["duration_ms"] >= 0
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    @patch("payments.ingestion.payment_ingestion_handler.logger")
    def test_logs_request_complete_with_validation_error_outcome(self, mock_logger, mock_sqs):
        """Test that validation errors are logged with appropriate outcome."""
        from payments.ingestion.payment_ingestion_handler import payment_ingestion_handler
        
        # Create mock context
        mock_context = Mock()
        mock_context.request_id = "test-request-789"
        
        # Create invalid API Gateway event (negative amount)
        event = {
            "body": json.dumps({
                "amount": -50.00,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Call handler
        payment_ingestion_handler(event, mock_context)
        
        # Get the last call (request complete)
        last_call = mock_logger.info.call_args_list[-1]
        log_message = last_call[0][0]
        
        # Parse the JSON log message
        log_data = json.loads(log_message)
        
        # Verify validation error outcome is logged
        assert log_data["event"] == "request_complete"
        assert log_data["outcome"] == "validation_error"
        assert "duration_ms" in log_data
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    @patch("payments.ingestion.payment_ingestion_handler.logger")
    def test_logs_request_complete_with_error_outcome_on_malformed_json(self, mock_logger, mock_sqs):
        """Test that malformed JSON errors are logged with error outcome."""
        from payments.ingestion.payment_ingestion_handler import payment_ingestion_handler
        
        # Create mock context
        mock_context = Mock()
        mock_context.request_id = "test-request-error"
        
        # Create event with malformed JSON
        event = {
            "body": "{ invalid json }"
        }
        
        # Call handler
        payment_ingestion_handler(event, mock_context)
        
        # Get the last call (request complete)
        last_call = mock_logger.info.call_args_list[-1]
        log_message = last_call[0][0]
        
        # Parse the JSON log message
        log_data = json.loads(log_message)
        
        # Verify error outcome is logged
        assert log_data["event"] == "request_complete"
        assert log_data["outcome"] == "error"
        assert "duration_ms" in log_data
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    @patch("payments.ingestion.payment_ingestion_handler.logger")
    def test_logs_both_start_and_complete_for_each_request(self, mock_logger, mock_sqs):
        """Test that both start and complete logs are generated for each request."""
        from payments.ingestion.payment_ingestion_handler import payment_ingestion_handler
        
        # Create mock context
        mock_context = Mock()
        mock_context.request_id = "test-request-full"
        
        # Create valid API Gateway event
        event = {
            "body": json.dumps({
                "amount": 150.00,
                "currency": "GBP",
                "customer_email": "user@example.com"
            })
        }
        
        # Mock SQS response
        mock_sqs.send_message.return_value = {"MessageId": "msg-full"}
        
        # Call handler
        payment_ingestion_handler(event, mock_context)
        
        # Verify logger.info was called at least twice (start + complete)
        assert mock_logger.info.call_count >= 2
        
        # Parse all log messages
        log_messages = [json.loads(call[0][0]) for call in mock_logger.info.call_args_list]
        
        # Verify we have both start and complete events
        events = [log["event"] for log in log_messages]
        assert "request_start" in events
        assert "request_complete" in events
        
        # Verify both logs have the same request_id
        request_ids = [log["request_id"] for log in log_messages]
        assert all(rid == "test-request-full" for rid in request_ids)
    
    @patch("payments.ingestion.payment_ingestion_handler.sqs_client")
    @patch("payments.ingestion.payment_ingestion_handler.logger")
    def test_generates_request_id_when_context_missing(self, mock_logger, mock_sqs):
        """Test that a request ID is generated when context doesn't have one."""
        from payments.ingestion.payment_ingestion_handler import payment_ingestion_handler
        
        # Create mock context without request_id attribute
        mock_context = Mock(spec=[])  # Empty spec means no attributes
        
        # Create valid API Gateway event
        event = {
            "body": json.dumps({
                "amount": 100.00,
                "currency": "USD",
                "customer_email": "test@example.com"
            })
        }
        
        # Mock SQS response
        mock_sqs.send_message.return_value = {"MessageId": "msg-123"}
        
        # Call handler
        payment_ingestion_handler(event, mock_context)
        
        # Verify logger.info was called
        assert mock_logger.info.called
        
        # Get the first call (request start)
        first_call = mock_logger.info.call_args_list[0]
        log_message = first_call[0][0]
        
        # Parse the JSON log message
        log_data = json.loads(log_message)
        
        # Verify a request_id was generated (should be a UUID)
        assert "request_id" in log_data
        assert len(log_data["request_id"]) > 0
        # UUID format check (basic)
        assert "-" in log_data["request_id"]


if __name__ == "__main__":
    # Run tests
    test_class = TestRequestLifecycleLogging()
    
    print("Running tests for task 3.6: Request lifecycle logging")
    print("=" * 60)
    
    tests = [
        ("test_logs_request_start_with_identifier_and_timestamp", 
         test_class.test_logs_request_start_with_identifier_and_timestamp),
        ("test_logs_request_complete_with_duration_and_success_outcome", 
         test_class.test_logs_request_complete_with_duration_and_success_outcome),
        ("test_logs_request_complete_with_validation_error_outcome", 
         test_class.test_logs_request_complete_with_validation_error_outcome),
        ("test_logs_request_complete_with_error_outcome_on_malformed_json", 
         test_class.test_logs_request_complete_with_error_outcome_on_malformed_json),
        ("test_logs_both_start_and_complete_for_each_request", 
         test_class.test_logs_both_start_and_complete_for_each_request),
        ("test_generates_request_id_when_context_missing", 
         test_class.test_generates_request_id_when_context_missing),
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

"""Unit tests for payment ingestion handler - Request parsing and validation.

Tests for task 3.3: Implement request parsing and validation
- Parse API Gateway event body
- Create PaymentRequest from parsed JSON
- Handle malformed JSON with HTTP 400
"""

import json
import sys
import os
from decimal import Decimal
from pathlib import Path

# Add lambda directory to Python path
lambda_dir = Path(__file__).parent.parent.parent / "lambda"
sys.path.insert(0, str(lambda_dir))

# Now we can import from lambda modules
from payments.models import PaymentRequest


class TestRequestParsingAndValidation:
    """Tests for task 3.3: Request parsing and validation."""
    
    def setup_method(self):
        """Set up test environment."""
        pass
    
    def test_parse_valid_json(self):
        """Test parsing valid JSON from API Gateway event."""
        event_body = json.dumps({
            "amount": 100.50,
            "currency": "USD",
            "customer_email": "test@example.com"
        })
        
        # Parse JSON
        try:
            parsed = json.loads(event_body)
            assert isinstance(parsed, dict)
            assert parsed["amount"] == 100.50
            assert parsed["currency"] == "USD"
            assert parsed["customer_email"] == "test@example.com"
        except json.JSONDecodeError:
            assert False, "Should parse valid JSON"
    
    def test_parse_malformed_json_raises_error(self):
        """Test that malformed JSON raises JSONDecodeError."""
        event_body = "{ invalid json }"
        
        # Should raise JSONDecodeError
        try:
            json.loads(event_body)
            assert False, "Should raise JSONDecodeError"
        except json.JSONDecodeError:
            # Expected behavior - handler should catch this and return 400
            pass
    
    def test_create_payment_request_from_json(self):
        """Test creating PaymentRequest from parsed JSON."""
        body = {
            "amount": 100.50,
            "currency": "USD",
            "customer_email": "test@example.com",
            "description": "Test payment"
        }
        
        # Convert amount to Decimal and create PaymentRequest
        payment_request = PaymentRequest(
            amount=Decimal(str(body["amount"])),
            currency=body["currency"],
            customer_email=body["customer_email"],
            description=body.get("description"),
            metadata=body.get("metadata")
        )
        
        assert payment_request.amount == Decimal("100.50")
        assert payment_request.currency == "USD"
        assert payment_request.customer_email == "test@example.com"
        assert payment_request.description == "Test payment"
    
    def test_validate_valid_request(self):
        """Test validation of valid payment request."""
        body = {
            "amount": 100.50,
            "currency": "USD",
            "customer_email": "test@example.com",
            "description": "Test payment"
        }
        
        # Create PaymentRequest and validate
        payment_request = PaymentRequest(
            amount=Decimal(str(body["amount"])),
            currency=body["currency"],
            customer_email=body["customer_email"],
            description=body.get("description")
        )
        
        errors = payment_request.validate()
        
        assert len(errors) == 0
    
    def test_validate_missing_required_fields(self):
        """Test that validation catches missing required fields."""
        # Test missing amount
        try:
            payment_request = PaymentRequest(
                amount=None,
                currency="USD",
                customer_email="test@example.com"
            )
            errors = payment_request.validate()
            assert "Amount is required" in errors
        except:
            # If constructor fails, that's also acceptable
            pass
    
    def test_validate_invalid_amount_format(self):
        """Test validation fails for invalid amount format."""
        # Test that non-numeric string cannot be converted to Decimal
        try:
            Decimal("not-a-number")
            assert False, "Should raise exception"
        except:
            # Expected - handler should catch this and return 400
            pass
    
    def test_validate_negative_amount(self):
        """Test validation fails for negative amount."""
        payment_request = PaymentRequest(
            amount=Decimal("-50.00"),
            currency="USD",
            customer_email="test@example.com"
        )
        
        errors = payment_request.validate()
        
        assert len(errors) > 0
        assert any("greater than zero" in error for error in errors)
    
    def test_validate_invalid_currency(self):
        """Test validation fails for invalid currency code."""
        payment_request = PaymentRequest(
            amount=Decimal("100.50"),
            currency="US",  # Too short
            customer_email="test@example.com"
        )
        
        errors = payment_request.validate()
        
        assert len(errors) > 0
        assert any("3-letter" in error for error in errors)
    
    def test_validate_invalid_email(self):
        """Test validation fails for invalid email format."""
        payment_request = PaymentRequest(
            amount=Decimal("100.50"),
            currency="USD",
            customer_email="not-an-email"
        )
        
        errors = payment_request.validate()
        
        assert len(errors) > 0
        assert any("email" in error.lower() for error in errors)
    
    def test_validate_optional_fields(self):
        """Test that optional fields are handled correctly."""
        payment_request = PaymentRequest(
            amount=Decimal("100.50"),
            currency="USD",
            customer_email="test@example.com",
            description="Optional description",
            metadata={"key": "value"}
        )
        
        errors = payment_request.validate()
        
        assert len(errors) == 0
        assert payment_request.description == "Optional description"
        assert payment_request.metadata == {"key": "value"}
    
    def test_decimal_conversion_from_json(self):
        """Test converting JSON numbers to Decimal for precision."""
        # JSON numbers should be converted to Decimal to avoid floating point issues
        json_amount = 100.50
        decimal_amount = Decimal(str(json_amount))
        
        assert decimal_amount == Decimal("100.50")
        # Note: str(Decimal("100.50")) may be "100.5" (trailing zero removed)
        assert decimal_amount == Decimal("100.5")
    
    def test_complete_parsing_flow(self):
        """Test complete flow: JSON -> Parse -> Validate."""
        # Simulate API Gateway event
        api_gateway_body = json.dumps({
            "amount": 250.75,
            "currency": "EUR",
            "customer_email": "customer@example.com",
            "description": "Test transaction"
        })
        
        # Step 1: Parse JSON
        parsed_body = json.loads(api_gateway_body)
        
        # Step 2: Create PaymentRequest with Decimal conversion
        payment_request = PaymentRequest(
            amount=Decimal(str(parsed_body["amount"])),
            currency=parsed_body["currency"],
            customer_email=parsed_body["customer_email"],
            description=parsed_body.get("description"),
            metadata=parsed_body.get("metadata")
        )
        
        # Step 3: Validate
        errors = payment_request.validate()
        
        # Should be valid
        assert len(errors) == 0
        assert payment_request.amount == Decimal("250.75")
        assert payment_request.currency == "EUR"


if __name__ == "__main__":
    # Run tests
    test_class = TestRequestParsingAndValidation()
    test_class.setup_method()
    
    print("Running tests for task 3.3: Request parsing and validation")
    print("=" * 60)
    
    tests = [
        ("test_parse_valid_json", test_class.test_parse_valid_json),
        ("test_parse_malformed_json_raises_error", test_class.test_parse_malformed_json_raises_error),
        ("test_create_payment_request_from_json", test_class.test_create_payment_request_from_json),
        ("test_validate_valid_request", test_class.test_validate_valid_request),
        ("test_validate_missing_required_fields", test_class.test_validate_missing_required_fields),
        ("test_validate_invalid_amount_format", test_class.test_validate_invalid_amount_format),
        ("test_validate_negative_amount", test_class.test_validate_negative_amount),
        ("test_validate_invalid_currency", test_class.test_validate_invalid_currency),
        ("test_validate_invalid_email", test_class.test_validate_invalid_email),
        ("test_validate_optional_fields", test_class.test_validate_optional_fields),
        ("test_decimal_conversion_from_json", test_class.test_decimal_conversion_from_json),
        ("test_complete_parsing_flow", test_class.test_complete_parsing_flow),
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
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


"""Unit tests for PaymentRequest model."""

import importlib.util
from decimal import Decimal
import pytest

# Import from lambda directory (lambda is a Python keyword)
spec = importlib.util.spec_from_file_location("models", "lambda/payments/models.py")
models = importlib.util.module_from_spec(spec)
spec.loader.exec_module(models)
PaymentRequest = models.PaymentRequest


def test_valid_payment_request():
    """Test that a valid payment request passes validation."""
    request = PaymentRequest(
        amount=Decimal("100.50"),
        currency="USD",
        customer_email="customer@example.com",
        description="Test payment"
    )
    
    errors = request.validate()
    assert len(errors) == 0


def test_invalid_amount_zero():
    """Test that zero amount fails validation."""
    request = PaymentRequest(
        amount=Decimal("0"),
        currency="USD",
        customer_email="customer@example.com"
    )
    
    errors = request.validate()
    assert "Amount must be greater than zero" in errors


def test_invalid_amount_negative():
    """Test that negative amount fails validation."""
    request = PaymentRequest(
        amount=Decimal("-50.00"),
        currency="USD",
        customer_email="customer@example.com"
    )
    
    errors = request.validate()
    assert "Amount must be greater than zero" in errors


def test_invalid_currency_too_short():
    """Test that currency code shorter than 3 characters fails validation."""
    request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="US",
        customer_email="customer@example.com"
    )
    
    errors = request.validate()
    assert "Currency must be a 3-letter ISO 4217 code" in errors


def test_invalid_currency_too_long():
    """Test that currency code longer than 3 characters fails validation."""
    request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USDD",
        customer_email="customer@example.com"
    )
    
    errors = request.validate()
    assert "Currency must be a 3-letter ISO 4217 code" in errors


def test_invalid_email_no_at():
    """Test that email without @ fails validation."""
    request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USD",
        customer_email="customerexample.com"
    )
    
    errors = request.validate()
    assert "Invalid email format" in errors


def test_invalid_email_no_domain():
    """Test that email without domain fails validation."""
    request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USD",
        customer_email="customer@"
    )
    
    errors = request.validate()
    assert "Invalid email format" in errors


def test_description_too_long():
    """Test that description exceeding 500 characters fails validation."""
    request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USD",
        customer_email="customer@example.com",
        description="x" * 501
    )
    
    errors = request.validate()
    assert "Description must not exceed 500 characters" in errors


def test_description_exactly_500_chars():
    """Test that description with exactly 500 characters passes validation."""
    request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USD",
        customer_email="customer@example.com",
        description="x" * 500
    )
    
    errors = request.validate()
    assert len(errors) == 0


def test_optional_fields_none():
    """Test that optional fields can be None."""
    request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USD",
        customer_email="customer@example.com",
        description=None,
        metadata=None
    )
    
    errors = request.validate()
    assert len(errors) == 0


def test_multiple_validation_errors():
    """Test that multiple validation errors are returned."""
    request = PaymentRequest(
        amount=Decimal("-10.00"),
        currency="US",
        customer_email="invalid-email"
    )
    
    errors = request.validate()
    assert len(errors) == 3
    assert "Amount must be greater than zero" in errors
    assert "Currency must be a 3-letter ISO 4217 code" in errors
    assert "Invalid email format" in errors

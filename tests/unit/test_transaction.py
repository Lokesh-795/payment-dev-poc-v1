"""Unit tests for Transaction data model."""

import importlib.util
from decimal import Decimal
from datetime import datetime
import pytest

# Import from lambda directory (lambda is a Python keyword)
spec = importlib.util.spec_from_file_location("models", "lambda/payments/models.py")
models = importlib.util.module_from_spec(spec)
spec.loader.exec_module(models)
PaymentRequest = models.PaymentRequest
Transaction = models.Transaction


def test_transaction_from_payment_request():
    """Test creating a Transaction from a PaymentRequest."""
    # Arrange
    payment_request = PaymentRequest(
        amount=Decimal("100.50"),
        currency="USD",
        customer_email="customer@example.com",
        description="Test payment",
        metadata={"order_id": "12345"}
    )
    
    # Act
    transaction = Transaction.from_payment_request(payment_request)
    
    # Assert
    assert transaction.amount == Decimal("100.50")
    assert transaction.currency == "USD"
    assert transaction.customer_email == "customer@example.com"
    assert transaction.description == "Test payment"
    assert transaction.metadata == {"order_id": "12345"}
    assert transaction.status == "COMPLETED"
    assert transaction.transaction_id is not None
    assert len(transaction.transaction_id) == 36  # UUID format
    assert transaction.timestamp.endswith("Z")
    assert transaction.processing_timestamp.endswith("Z")
    assert len(transaction.date) == 10  # YYYY-MM-DD format


def test_transaction_from_payment_request_without_optional_fields():
    """Test creating a Transaction without optional fields."""
    # Arrange
    payment_request = PaymentRequest(
        amount=Decimal("50.00"),
        currency="EUR",
        customer_email="user@test.com"
    )
    
    # Act
    transaction = Transaction.from_payment_request(payment_request)
    
    # Assert
    assert transaction.amount == Decimal("50.00")
    assert transaction.currency == "EUR"
    assert transaction.customer_email == "user@test.com"
    assert transaction.description is None
    assert transaction.metadata is None
    assert transaction.status == "COMPLETED"


def test_transaction_to_dynamodb_item():
    """Test converting Transaction to DynamoDB item format."""
    # Arrange
    payment_request = PaymentRequest(
        amount=Decimal("200.75"),
        currency="GBP",
        customer_email="test@example.com",
        description="Subscription payment",
        metadata={"subscription_id": "sub_123"}
    )
    transaction = Transaction.from_payment_request(payment_request)
    
    # Act
    item = transaction.to_dynamodb_item()
    
    # Assert
    assert item["transaction_id"] == transaction.transaction_id
    assert item["timestamp"] == transaction.timestamp
    assert item["amount"] == "200.75"  # Converted to string
    assert item["currency"] == "GBP"
    assert item["customer_email"] == "test@example.com"
    assert item["status"] == "COMPLETED"
    assert item["processing_timestamp"] == transaction.processing_timestamp
    assert item["date"] == transaction.date
    assert item["description"] == "Subscription payment"
    assert item["metadata"] == {"subscription_id": "sub_123"}


def test_transaction_to_dynamodb_item_without_optional_fields():
    """Test converting Transaction to DynamoDB item without optional fields."""
    # Arrange
    payment_request = PaymentRequest(
        amount=Decimal("100.00"),
        currency="USD",
        customer_email="user@test.com"
    )
    transaction = Transaction.from_payment_request(payment_request)
    
    # Act
    item = transaction.to_dynamodb_item()
    
    # Assert
    assert "description" not in item
    assert "metadata" not in item
    assert item["amount"] == "100.00"
    assert item["status"] == "COMPLETED"


def test_transaction_unique_ids():
    """Test that multiple transactions get unique IDs."""
    # Arrange
    payment_request = PaymentRequest(
        amount=Decimal("10.00"),
        currency="USD",
        customer_email="test@example.com"
    )
    
    # Act
    transaction1 = Transaction.from_payment_request(payment_request)
    transaction2 = Transaction.from_payment_request(payment_request)
    
    # Assert
    assert transaction1.transaction_id != transaction2.transaction_id

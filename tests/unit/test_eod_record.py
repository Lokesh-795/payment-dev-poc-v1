"""Unit tests for EODRecord data model."""

from decimal import Decimal
from glue.models import EODRecord


def test_eod_record_to_csv_row_with_description():
    """Test EODRecord converts to CSV row with description."""
    record = EODRecord(
        transaction_id="test-uuid-123",
        timestamp="2024-01-15T10:30:00Z",
        amount=Decimal("100.50"),
        currency="USD",
        customer_email="customer@example.com",
        description="Payment for order",
        status="COMPLETED"
    )
    
    csv_row = record.to_csv_row()
    
    assert csv_row == [
        "test-uuid-123",
        "2024-01-15T10:30:00Z",
        "100.50",
        "USD",
        "customer@example.com",
        "Payment for order",
        "COMPLETED"
    ]


def test_eod_record_to_csv_row_without_description():
    """Test EODRecord converts to CSV row with empty description."""
    record = EODRecord(
        transaction_id="test-uuid-456",
        timestamp="2024-01-15T11:45:00Z",
        amount=Decimal("250.00"),
        currency="EUR",
        customer_email="another@example.com",
        description=None,
        status="COMPLETED"
    )
    
    csv_row = record.to_csv_row()
    
    assert csv_row == [
        "test-uuid-456",
        "2024-01-15T11:45:00Z",
        "250.00",
        "EUR",
        "another@example.com",
        "",
        "COMPLETED"
    ]


def test_eod_record_preserves_decimal_precision():
    """Test EODRecord preserves decimal precision in CSV output."""
    record = EODRecord(
        transaction_id="test-uuid-789",
        timestamp="2024-01-15T12:00:00Z",
        amount=Decimal("99.99"),
        currency="GBP",
        customer_email="test@example.com",
        description="Test payment",
        status="COMPLETED"
    )
    
    csv_row = record.to_csv_row()
    
    assert csv_row[2] == "99.99"

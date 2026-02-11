"""Data models for payment processing."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional, Dict, Any


@dataclass
class PaymentRequest:
    """Represents an incoming payment request."""
    
    amount: Decimal
    currency: str
    customer_email: str
    description: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def validate(self) -> list[str]:
        """
        Validates the payment request.
        
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        
        # Validate amount
        if self.amount is None:
            errors.append("Amount is required")
        elif self.amount <= 0:
            errors.append("Amount must be greater than zero")
        
        # Validate currency
        if not self.currency:
            errors.append("Currency is required")
        elif len(self.currency) != 3:
            errors.append("Currency must be a 3-letter ISO 4217 code")
        
        # Validate email
        if not self.customer_email:
            errors.append("Customer email is required")
        elif not self._is_valid_email(self.customer_email):
            errors.append("Invalid email format")
        
        # Validate description length
        if self.description and len(self.description) > 500:
            errors.append("Description must not exceed 500 characters")
        
        return errors
    
    @staticmethod
    def _is_valid_email(email: str) -> bool:
        """Basic email validation."""
        if not email:
            return False
        return "@" in email and "." in email.split("@")[1]


@dataclass
class Transaction:
    """Represents a stored payment transaction."""
    
    transaction_id: str
    timestamp: str
    amount: Decimal
    currency: str
    customer_email: str
    status: str
    processing_timestamp: str
    date: str
    description: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    @classmethod
    def from_payment_request(cls, request: PaymentRequest) -> "Transaction":
        """
        Creates a Transaction from a PaymentRequest.
        
        Args:
            request: Validated payment request
            
        Returns:
            New Transaction instance
        """
        from datetime import datetime, UTC
        import uuid
        
        now = datetime.now(UTC)
        return cls(
            transaction_id=str(uuid.uuid4()),
            timestamp=now.isoformat().replace('+00:00', 'Z'),
            amount=request.amount,
            currency=request.currency,
            customer_email=request.customer_email,
            description=request.description,
            metadata=request.metadata,
            status="COMPLETED",
            processing_timestamp=now.isoformat().replace('+00:00', 'Z'),
            date=now.strftime("%Y-%m-%d")
        )
    
    def to_dynamodb_item(self) -> dict:
        """Converts transaction to DynamoDB item format."""
        item = {
            "transaction_id": self.transaction_id,
            "timestamp": self.timestamp,
            "amount": str(self.amount),
            "currency": self.currency,
            "customer_email": self.customer_email,
            "status": self.status,
            "processing_timestamp": self.processing_timestamp,
            "date": self.date
        }
        
        if self.description:
            item["description"] = self.description
        
        if self.metadata:
            item["metadata"] = self.metadata
        
        return item

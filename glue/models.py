"""Data models for EOD file generation."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional


@dataclass
class EODRecord:
    """Represents a transaction record in the EOD file."""
    
    transaction_id: str
    timestamp: str
    amount: Decimal
    currency: str
    customer_email: str
    description: Optional[str]
    status: str
    
    def to_csv_row(self) -> list[str]:
        """
        Converts record to CSV row format.
        
        Returns:
            List of strings representing CSV row values
        """
        return [
            self.transaction_id,
            self.timestamp,
            str(self.amount),
            self.currency,
            self.customer_email,
            self.description or "",
            self.status
        ]

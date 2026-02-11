"""Logging helper for Lambda functions.

This module provides structured logging utilities that follow
the observability requirements (7.1, 7.2, 7.3).
"""

import json
import logging
import time
from typing import Any, Optional
from datetime import datetime


def get_logger(name: str) -> logging.Logger:
    """
    Get a configured logger instance.
    
    Args:
        name: Logger name (typically __name__)
        
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    return logger


def log_request_start(logger: logging.Logger, request_id: str, context: Optional[dict] = None) -> float:
    """
    Log the start of request processing.
    
    Args:
        logger: Logger instance
        request_id: Unique request identifier
        context: Optional additional context
        
    Returns:
        Start timestamp for duration calculation
    """
    start_time = time.time()
    log_data = {
        "event": "request_start",
        "request_id": request_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }
    
    if context:
        log_data["context"] = context
    
    logger.info(json.dumps(log_data))
    return start_time


def log_request_complete(
    logger: logging.Logger,
    request_id: str,
    start_time: float,
    outcome: str,
    context: Optional[dict] = None
) -> None:
    """
    Log the completion of request processing.
    
    Args:
        logger: Logger instance
        request_id: Unique request identifier
        start_time: Start timestamp from log_request_start
        outcome: Processing outcome (success, error, etc.)
        context: Optional additional context
    """
    duration_ms = (time.time() - start_time) * 1000
    log_data = {
        "event": "request_complete",
        "request_id": request_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "duration_ms": round(duration_ms, 2),
        "outcome": outcome,
    }
    
    if context:
        log_data["context"] = context
    
    logger.info(json.dumps(log_data))


def log_error(
    logger: logging.Logger,
    request_id: str,
    error: Exception,
    context: Optional[dict] = None
) -> None:
    """
    Log an error with full context.
    
    Args:
        logger: Logger instance
        request_id: Unique request identifier
        error: Exception that occurred
        context: Optional additional context
    """
    log_data = {
        "event": "error",
        "request_id": request_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "error_type": type(error).__name__,
        "error_message": str(error),
    }
    
    if context:
        log_data["context"] = context
    
    logger.error(json.dumps(log_data), exc_info=True)


def sanitize_log_data(data: dict[str, Any]) -> dict[str, Any]:
    """
    Remove sensitive information from log data.
    
    Ensures compliance with requirements 7.5 and 10.3:
    - No card numbers
    - No CVV codes
    - No other sensitive payment information
    
    Args:
        data: Dictionary that may contain sensitive data
        
    Returns:
        Sanitized dictionary safe for logging
    """
    sensitive_fields = {
        "card_number",
        "cvv",
        "cvv2",
        "card_cvv",
        "security_code",
        "pin",
        "password",
    }
    
    sanitized = {}
    for key, value in data.items():
        key_lower = key.lower()
        
        # Skip sensitive fields
        if any(sensitive in key_lower for sensitive in sensitive_fields):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = sanitize_log_data(value)
        elif isinstance(value, list):
            sanitized[key] = [
                sanitize_log_data(item) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            sanitized[key] = value
    
    return sanitized

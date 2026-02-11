"""Error response formatter for API Gateway responses.

This module provides utilities to format error responses consistently
according to the API error model defined in the design document.
"""

import json
from typing import Any, Optional


def format_error_response(
    status_code: int,
    error_code: str,
    message: str,
    details: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    """
    Format an error response for API Gateway.
    
    All API errors follow this structure:
    {
        "code": "ERROR_CODE",
        "message": "Human-readable error message",
        "details": {
            "field": "field_name",
            "error": "specific validation error"
        }
    }
    
    Args:
        status_code: HTTP status code
        error_code: Machine-readable error code
        message: Human-readable error message
        details: Optional additional error details
        
    Returns:
        API Gateway proxy response dictionary
    """
    error_body = {
        "code": error_code,
        "message": message,
    }
    
    if details:
        error_body["details"] = details
    
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
        },
        "body": json.dumps(error_body),
    }


def format_success_response(
    status_code: int,
    body: dict[str, Any]
) -> dict[str, Any]:
    """
    Format a success response for API Gateway.
    
    Args:
        status_code: HTTP status code
        body: Response body dictionary
        
    Returns:
        API Gateway proxy response dictionary
    """
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
        },
        "body": json.dumps(body),
    }


def format_validation_error(field: str, error: str) -> dict[str, Any]:
    """
    Format a validation error response (HTTP 400).
    
    Args:
        field: Field name that failed validation
        error: Validation error message
        
    Returns:
        API Gateway proxy response dictionary
    """
    return format_error_response(
        status_code=400,
        error_code="INVALID_REQUEST",
        message="Request validation failed",
        details={
            "field": field,
            "error": error,
        }
    )


def format_service_unavailable_error(service: str) -> dict[str, Any]:
    """
    Format a service unavailable error response (HTTP 503).
    
    Args:
        service: Name of the unavailable service
        
    Returns:
        API Gateway proxy response dictionary
    """
    return format_error_response(
        status_code=503,
        error_code="SERVICE_UNAVAILABLE",
        message=f"Service temporarily unavailable: {service}",
    )


def format_internal_error() -> dict[str, Any]:
    """
    Format an internal server error response (HTTP 500).
    
    Returns:
        API Gateway proxy response dictionary
    """
    return format_error_response(
        status_code=500,
        error_code="INTERNAL_ERROR",
        message="An unexpected error occurred",
    )


def sanitize_response(response: dict[str, Any]) -> dict[str, Any]:
    """
    Sanitize response to ensure no internal resource identifiers are exposed.
    
    Ensures compliance with requirement 10.2:
    - No ARNs
    - No table names
    - No queue URLs
    - No internal AWS resource identifiers
    
    Args:
        response: API Gateway response dictionary
        
    Returns:
        Sanitized response
    """
    # Parse body if it's a string
    if isinstance(response.get("body"), str):
        try:
            body = json.loads(response["body"])
        except (json.JSONDecodeError, KeyError):
            return response
    else:
        body = response.get("body", {})
    
    # List of patterns that indicate internal resource identifiers
    sensitive_patterns = [
        "arn:",
        "queue_url",
        "table_name",
        "bucket_name",
        "topic_arn",
        "role_arn",
    ]
    
    # Remove any fields that contain internal identifiers
    sanitized_body = {}
    for key, value in body.items():
        key_lower = key.lower()
        value_str = str(value).lower() if value else ""
        
        # Check if key or value contains sensitive patterns
        is_sensitive = any(
            pattern in key_lower or pattern in value_str
            for pattern in sensitive_patterns
        )
        
        if not is_sensitive:
            sanitized_body[key] = value
    
    # Return sanitized response
    return {
        **response,
        "body": json.dumps(sanitized_body),
    }

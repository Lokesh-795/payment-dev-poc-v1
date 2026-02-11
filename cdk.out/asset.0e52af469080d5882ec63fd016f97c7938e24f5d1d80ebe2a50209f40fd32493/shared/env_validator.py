"""Environment variable validation for Lambda functions.

This module provides startup validation for required environment variables,
ensuring fail-fast behavior with clear error messages (Requirement 8.6).
"""

import os
from typing import List


class EnvironmentValidationError(Exception):
    """Raised when required environment variables are missing."""
    pass


def validate_required_env_vars(required_vars: List[str]) -> None:
    """
    Validate that all required environment variables are present.
    
    This function implements Requirement 8.6: "WHEN any required environment
    variable is missing, THE Lambda SHALL fail immediately on startup with
    a clear error message."
    
    Args:
        required_vars: List of required environment variable names
        
    Raises:
        EnvironmentValidationError: If any required variable is missing
        
    Example:
        >>> validate_required_env_vars(["PAYMENT_QUEUE_URL", "TABLE_NAME"])
    """
    missing_vars = []
    
    for var_name in required_vars:
        value = os.environ.get(var_name)
        if not value:
            missing_vars.append(var_name)
    
    if missing_vars:
        error_message = (
            f"Missing required environment variable(s): {', '.join(missing_vars)}. "
            f"Lambda cannot start without these variables."
        )
        raise EnvironmentValidationError(error_message)


def get_required_env_var(var_name: str) -> str:
    """
    Get a required environment variable value.
    
    Args:
        var_name: Environment variable name
        
    Returns:
        Environment variable value
        
    Raises:
        EnvironmentValidationError: If the variable is missing or empty
    """
    value = os.environ.get(var_name)
    if not value:
        raise EnvironmentValidationError(
            f"Missing required environment variable: {var_name}. "
            f"Lambda cannot start without this variable."
        )
    return value

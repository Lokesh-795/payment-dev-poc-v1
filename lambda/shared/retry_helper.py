"""Retry helper with exponential backoff.

This module provides utilities for retrying operations with exponential backoff
according to the system's retry strategy.

Requirements: 9.5
"""

import time
import logging
from typing import Callable, TypeVar, Optional
from functools import wraps

# Backoff configuration from design document
INITIAL_DELAY = 1  # seconds
MAX_DELAY = 60  # seconds
MULTIPLIER = 2
MAX_ATTEMPTS = 3

T = TypeVar('T')


def exponential_backoff(
    attempt: int,
    initial_delay: float = INITIAL_DELAY,
    max_delay: float = MAX_DELAY,
    multiplier: float = MULTIPLIER
) -> float:
    """
    Calculate exponential backoff delay for a given attempt.
    
    Args:
        attempt: Current attempt number (0-indexed)
        initial_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        multiplier: Backoff multiplier
        
    Returns:
        Delay in seconds for this attempt
        
    Requirements: 9.5
    """
    delay = initial_delay * (multiplier ** attempt)
    return min(delay, max_delay)


def retry_with_backoff(
    func: Callable[..., T],
    max_attempts: int = MAX_ATTEMPTS,
    initial_delay: float = INITIAL_DELAY,
    max_delay: float = MAX_DELAY,
    multiplier: float = MULTIPLIER,
    retryable_exceptions: tuple = (Exception,),
    logger: Optional[logging.Logger] = None
) -> T:
    """
    Retry a function with exponential backoff.
    
    Args:
        func: Function to retry
        max_attempts: Maximum number of attempts
        initial_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        multiplier: Backoff multiplier
        retryable_exceptions: Tuple of exception types to retry on
        logger: Optional logger for retry events
        
    Returns:
        Result of successful function call
        
    Raises:
        Last exception if all attempts fail
        
    Requirements: 9.5
    """
    last_exception = None
    
    for attempt in range(max_attempts):
        try:
            return func()
        except retryable_exceptions as e:
            last_exception = e
            
            if attempt < max_attempts - 1:
                delay = exponential_backoff(
                    attempt,
                    initial_delay=initial_delay,
                    max_delay=max_delay,
                    multiplier=multiplier
                )
                
                if logger:
                    logger.warning(
                        f"Attempt {attempt + 1}/{max_attempts} failed: {str(e)}. "
                        f"Retrying in {delay:.2f} seconds..."
                    )
                
                time.sleep(delay)
            else:
                if logger:
                    logger.error(
                        f"All {max_attempts} attempts failed. Last error: {str(e)}"
                    )
    
    # All attempts failed
    raise last_exception


def with_retry(
    max_attempts: int = MAX_ATTEMPTS,
    initial_delay: float = INITIAL_DELAY,
    max_delay: float = MAX_DELAY,
    multiplier: float = MULTIPLIER,
    retryable_exceptions: tuple = (Exception,)
):
    """
    Decorator for retrying functions with exponential backoff.
    
    Args:
        max_attempts: Maximum number of attempts
        initial_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        multiplier: Backoff multiplier
        retryable_exceptions: Tuple of exception types to retry on
        
    Returns:
        Decorated function
        
    Requirements: 9.5
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            return retry_with_backoff(
                lambda: func(*args, **kwargs),
                max_attempts=max_attempts,
                initial_delay=initial_delay,
                max_delay=max_delay,
                multiplier=multiplier,
                retryable_exceptions=retryable_exceptions
            )
        return wrapper
    return decorator

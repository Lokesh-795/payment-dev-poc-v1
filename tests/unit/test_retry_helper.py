"""Unit tests for retry helper with exponential backoff.

Tests verify the exponential backoff calculation and retry logic.

Requirements: 9.5
"""

import os
import sys
import time
import pytest
from unittest.mock import MagicMock

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'lambda'))

from shared.retry_helper import (
    exponential_backoff,
    retry_with_backoff,
    with_retry,
    INITIAL_DELAY,
    MAX_DELAY,
    MULTIPLIER,
    MAX_ATTEMPTS
)


def test_exponential_backoff_calculation():
    """
    Test exponential backoff delay calculation.
    
    Requirements: 9.5
    """
    # Attempt 0: 1 second
    assert exponential_backoff(0) == 1.0
    
    # Attempt 1: 2 seconds (1 * 2^1)
    assert exponential_backoff(1) == 2.0
    
    # Attempt 2: 4 seconds (1 * 2^2)
    assert exponential_backoff(2) == 4.0
    
    # Attempt 3: 8 seconds (1 * 2^3)
    assert exponential_backoff(3) == 8.0


def test_exponential_backoff_max_delay():
    """
    Test that exponential backoff respects maximum delay.
    
    Requirements: 9.5
    """
    # Large attempt number should cap at max delay (60 seconds)
    assert exponential_backoff(10) == 60.0
    assert exponential_backoff(100) == 60.0


def test_exponential_backoff_custom_parameters():
    """
    Test exponential backoff with custom parameters.
    
    Requirements: 9.5
    """
    # Custom initial delay
    assert exponential_backoff(0, initial_delay=2.0) == 2.0
    assert exponential_backoff(1, initial_delay=2.0) == 4.0
    
    # Custom multiplier
    assert exponential_backoff(1, multiplier=3.0) == 3.0
    assert exponential_backoff(2, multiplier=3.0) == 9.0
    
    # Custom max delay
    assert exponential_backoff(10, max_delay=10.0) == 10.0


def test_retry_with_backoff_success_first_attempt():
    """
    Test that successful function on first attempt doesn't retry.
    
    Requirements: 9.5
    """
    mock_func = MagicMock(return_value="success")
    
    result = retry_with_backoff(mock_func)
    
    assert result == "success"
    assert mock_func.call_count == 1


def test_retry_with_backoff_success_after_retries():
    """
    Test that function succeeds after retries.
    
    Requirements: 9.5
    """
    mock_func = MagicMock(side_effect=[
        Exception("Attempt 1 failed"),
        Exception("Attempt 2 failed"),
        "success"
    ])
    
    start_time = time.time()
    result = retry_with_backoff(
        mock_func,
        max_attempts=3,
        initial_delay=0.1,  # Use small delay for fast test
        max_delay=1.0
    )
    elapsed_time = time.time() - start_time
    
    assert result == "success"
    assert mock_func.call_count == 3
    # Should have delayed at least 0.1 + 0.2 = 0.3 seconds
    assert elapsed_time >= 0.3


def test_retry_with_backoff_all_attempts_fail():
    """
    Test that function raises exception after all attempts fail.
    
    Requirements: 9.5
    """
    mock_func = MagicMock(side_effect=Exception("Always fails"))
    
    with pytest.raises(Exception, match="Always fails"):
        retry_with_backoff(
            mock_func,
            max_attempts=3,
            initial_delay=0.01  # Use very small delay for fast test
        )
    
    assert mock_func.call_count == 3


def test_retry_with_backoff_specific_exceptions():
    """
    Test that only specified exceptions trigger retry.
    
    Requirements: 9.5
    """
    class RetryableError(Exception):
        pass
    
    class NonRetryableError(Exception):
        pass
    
    mock_func = MagicMock(side_effect=NonRetryableError("Don't retry this"))
    
    with pytest.raises(NonRetryableError):
        retry_with_backoff(
            mock_func,
            max_attempts=3,
            retryable_exceptions=(RetryableError,)
        )
    
    # Should fail immediately without retry
    assert mock_func.call_count == 1


def test_with_retry_decorator():
    """
    Test the with_retry decorator.
    
    Requirements: 9.5
    """
    call_count = 0
    
    @with_retry(max_attempts=3, initial_delay=0.01)
    def flaky_function():
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise Exception("Not yet")
        return "success"
    
    result = flaky_function()
    
    assert result == "success"
    assert call_count == 3


def test_default_configuration_matches_spec():
    """
    Test that default configuration matches design specification.
    
    Requirements: 9.5
    """
    # Verify defaults match design document
    assert INITIAL_DELAY == 1  # 1 second
    assert MAX_DELAY == 60  # 60 seconds
    assert MULTIPLIER == 2  # 2x
    assert MAX_ATTEMPTS == 3  # 3 attempts

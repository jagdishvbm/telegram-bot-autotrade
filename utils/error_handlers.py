"""
Error handling utilities for Telegram Bot AutoTrade.

Provides custom exception classes, a ``handle_error`` function,
a ``retry`` decorator, and a ``safe_execute`` context manager.
"""

import functools
import logging
import time
import traceback
from contextlib import contextmanager
from typing import Any, Callable, Generator, Optional, Tuple, Type

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------
class TradingError(Exception):
    """Raised for general trading-logic errors."""


class SignalParseError(Exception):
    """Raised when a signal message cannot be parsed."""


class APIError(Exception):
    """Raised when an external API call fails."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


# ---------------------------------------------------------------------------
# handle_error
# ---------------------------------------------------------------------------
def handle_error(error: Exception, context: str = "") -> None:
    """
    Log an error with full traceback and contextual information.

    Args:
        error: The exception instance to handle.
        context: Human-readable description of where the error occurred.
    """
    ctx = f"[{context}] " if context else ""
    logger.error("%s%s: %s", ctx, type(error).__name__, error)
    logger.debug("Traceback:\n%s", traceback.format_exc())


# ---------------------------------------------------------------------------
# retry decorator
# ---------------------------------------------------------------------------
def retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
) -> Callable:
    """
    Decorator that retries a function on exception.

    Args:
        max_attempts: Maximum number of call attempts (including the first).
        delay: Initial wait time in seconds between attempts.
        backoff: Multiplicative factor applied to *delay* after each failure.
        exceptions: Tuple of exception types that trigger a retry.

    Returns:
        The decorated function.

    Example::

        @retry(max_attempts=3, delay=0.5)
        def fetch_data(url: str) -> dict: ...
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            current_delay = delay
            last_exc: Optional[Exception] = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:  # type: ignore[misc]
                    last_exc = exc
                    if attempt < max_attempts:
                        logger.warning(
                            "Attempt %d/%d failed for %s: %s. Retrying in %.1fs…",
                            attempt,
                            max_attempts,
                            func.__name__,
                            exc,
                            current_delay,
                        )
                        time.sleep(current_delay)
                        current_delay *= backoff
                    else:
                        logger.error(
                            "All %d attempts failed for %s: %s",
                            max_attempts,
                            func.__name__,
                            exc,
                        )
            raise last_exc  # type: ignore[misc]

        return wrapper

    return decorator


# ---------------------------------------------------------------------------
# safe_execute context manager
# ---------------------------------------------------------------------------
@contextmanager
def safe_execute(
    func: Callable,
    *args: Any,
    context: str = "",
    default: Any = None,
    **kwargs: Any,
) -> Generator[Any, None, None]:
    """
    Context manager that executes *func* and suppresses any exceptions,
    logging them instead and yielding *default* on failure.

    Args:
        func: Callable to execute.
        *args: Positional arguments forwarded to *func*.
        context: Description used in log messages.
        default: Value yielded when *func* raises.
        **kwargs: Keyword arguments forwarded to *func*.

    Yields:
        The return value of *func*, or *default* on exception.

    Example::

        with safe_execute(risky_call, arg1, context="my_ctx") as result:
            print(result)
    """
    try:
        yield func(*args, **kwargs)
    except Exception as exc:
        handle_error(exc, context or getattr(func, "__name__", "safe_execute"))
        yield default  # type: ignore[misc]

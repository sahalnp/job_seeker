"""Reusable Python decorators for retry handling and execution timing."""

from __future__ import annotations

import functools
import time
from typing import Any, Callable, TypeVar

F = TypeVar("F", bound=Callable[..., Any])


def retry_on_error(
    retries: int = 3,
    delay: float = 2.0,
    exceptions: tuple[type[BaseException], ...] = (Exception,),
    reraise: bool = True,
    default: Any = None,
) -> Callable[[F], F]:
    """Retry a function call on transient errors with linear backoff."""

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exc: BaseException | None = None
            for attempt in range(1, max(1, retries) + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    last_exc = exc
                    if attempt < retries and delay > 0:
                        time.sleep(delay * attempt)
            if reraise and last_exc is not None:
                raise last_exc
            return default

        return wrapper  # type: ignore[return-value]

    return decorator


def log_execution(label: str | None = None) -> Callable[[F], F]:
    """Log when a pipeline step starts, finishes, and how long it took."""

    def decorator(func: F) -> F:
        name = label or func.__name__

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.monotonic()
            print(f"[START] {name}")
            try:
                return func(*args, **kwargs)
            finally:
                elapsed = time.monotonic() - start
                print(f"[DONE] {name} ({elapsed:.2f}s)")

        return wrapper  # type: ignore[return-value]

    return decorator

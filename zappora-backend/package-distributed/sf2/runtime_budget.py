"""Track remaining Lambda execution time for long-running SF2 stages."""

from __future__ import annotations

import time
from typing import Any, Optional

_DEADLINE_EPOCH: Optional[float] = None
_BUFFER_SECONDS = 30


def bind_lambda_context(context: Any, buffer_seconds: int = _BUFFER_SECONDS) -> None:
    """Bind poll/deadline helpers to the active Lambda context."""
    global _DEADLINE_EPOCH
    if context is None or not hasattr(context, "get_remaining_time_in_millis"):
        _DEADLINE_EPOCH = None
        return
    remaining_ms = context.get_remaining_time_in_millis()
    _DEADLINE_EPOCH = time.time() + max(0, remaining_ms) / 1000.0 - buffer_seconds


def clear_budget() -> None:
    global _DEADLINE_EPOCH
    _DEADLINE_EPOCH = None


def remaining_seconds() -> Optional[float]:
    if _DEADLINE_EPOCH is None:
        return None
    return max(0.0, _DEADLINE_EPOCH - time.time())


def effective_wait_seconds(default_seconds: int, minimum_seconds: int = 60) -> int:
    """
    Cap a blocking wait to remaining Lambda time.

    Returns 0 when insufficient budget remains (caller should skip sync wait).
    """
    remaining = remaining_seconds()
    if remaining is None:
        return default_seconds
    if remaining < minimum_seconds:
        return 0
    return int(min(default_seconds, remaining))

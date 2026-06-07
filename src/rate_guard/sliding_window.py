from __future__ import annotations

import math
import time

from rate_guard.base import RateLimiter, RateLimitResult
from rate_guard.store.base import RateLimiterStore


class SlidingWindow(RateLimiter):
    def __init__(
        self, limit: int, window_seconds: int, store: RateLimiterStore
    ) -> None:
        if limit <= 0:
            raise ValueError(f"limit must be positive, got {limit}")
        if window_seconds <= 0:
            raise ValueError(f"window_seconds must be positive, got {window_seconds}")
        super().__init__(store)
        self._limit = limit
        self._window_seconds = window_seconds

    def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        now = time.time()
        window_start = math.floor(now / self._window_seconds) * self._window_seconds
        elapsed_in_window = now - window_start

        # The previous window's weight decays linearly across the current window.
        # At the exact boundary (elapsed_in_window == 0) it counts in full; by the
        # moment the current window ends it counts for nothing. This is what makes
        # the estimate slide rather than reset in steps at each window edge.
        previous_weight = 1.0 - (elapsed_in_window / self._window_seconds)

        current_key = f"{key}:{int(window_start)}"
        previous_key = f"{key}:{int(window_start - self._window_seconds)}"

        # Increment before checking so the count is reserved atomically. Two
        # concurrent requests can therefore never both read an under-limit count
        # and proceed. A rejected request still counts toward its window, which
        # also dampens sustained floods.
        current_count = self._store.increment(
            current_key, ttl_seconds=2 * self._window_seconds
        )
        previous_count = self._store.get_count(previous_key)

        estimated = previous_count * previous_weight + current_count
        allowed = estimated <= self._limit

        remaining = max(0, self._limit - math.ceil(estimated))
        result: RateLimitResult = {
            "limit": self._limit,
            "remaining": remaining,
            "reset_at": float(window_start + self._window_seconds),
        }
        return allowed, result

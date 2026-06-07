from __future__ import annotations

import time

from rate_guard._core import (
    evaluate_sliding_window,
    namespaced_key,
    require_positive,
    sliding_window_keys,
)
from rate_guard.base import RateLimiter, RateLimitResult
from rate_guard.store.base import RateLimiterStore


class SlidingWindow(RateLimiter):
    def __init__(
        self,
        limit: int,
        window_seconds: int,
        store: RateLimiterStore,
        namespace: str = "",
    ) -> None:
        require_positive("limit", limit)
        require_positive("window_seconds", window_seconds)
        super().__init__(store)
        self._limit = limit
        self._window_seconds = window_seconds
        self._namespace = namespace

    def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        now = time.time()
        current_key, previous_key, window_start = sliding_window_keys(
            namespaced_key(self._namespace, key), self._window_seconds, now
        )

        # Increment before checking so the count is reserved atomically. Two
        # concurrent requests can therefore never both read an under-limit count
        # and proceed. A rejected request still counts toward its window, which
        # also dampens sustained floods.
        current_count = self._store.increment(
            current_key, ttl_seconds=2 * self._window_seconds
        )
        previous_count = self._store.get_count(previous_key)
        return evaluate_sliding_window(
            self._limit,
            self._window_seconds,
            current_count,
            previous_count,
            now,
            window_start,
        )

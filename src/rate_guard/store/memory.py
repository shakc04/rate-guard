from __future__ import annotations

import threading
import time

from rate_guard.store.base import RateLimiterStore


class MemoryStore(RateLimiterStore):
    def __init__(self) -> None:
        self._buckets: dict[str, tuple[float, float, float]] = {}
        self._counters: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()

    def get_bucket(self, key: str) -> tuple[float, float] | None:
        with self._lock:
            entry = self._buckets.get(key)
            if entry is None:
                return None
            tokens, last_refill, expires_at = entry
            if expires_at <= time.time():
                del self._buckets[key]
                return None
            return tokens, last_refill

    def set_bucket(
        self, key: str, tokens: float, last_refill: float, ttl_seconds: float
    ) -> None:
        with self._lock:
            self._buckets[key] = (tokens, last_refill, time.time() + ttl_seconds)

    def increment(self, key: str, ttl_seconds: int) -> int:
        with self._lock:
            now = time.time()
            entry = self._counters.get(key)
            if entry is None or entry[1] <= now:
                self._counters[key] = (1, now + ttl_seconds)
                return 1
            count = entry[0] + 1
            self._counters[key] = (count, entry[1])
            return count

    def get_count(self, key: str) -> int:
        with self._lock:
            entry = self._counters.get(key)
            if entry is None or entry[1] <= time.time():
                return 0
            return entry[0]

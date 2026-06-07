from __future__ import annotations

import asyncio
import time

from rate_guard.store.async_base import AsyncRateLimiterStore


class AsyncMemoryStore(AsyncRateLimiterStore):
    def __init__(self) -> None:
        self._buckets: dict[str, tuple[float, float, float]] = {}
        self._counters: dict[str, tuple[int, float]] = {}
        # MemoryStore guards its dicts with a threading.Lock because its callers
        # are OS threads. Here the callers are coroutines on one event loop, and a
        # threading.Lock would block that single thread and stall the loop. An
        # asyncio.Lock yields instead, and it is still required: the read, compute,
        # and write inside increment must not be split across an await by another
        # coroutine that observes the same pre-increment value.
        self._lock = asyncio.Lock()

    async def get_bucket(self, key: str) -> tuple[float, float] | None:
        async with self._lock:
            entry = self._buckets.get(key)
            if entry is None:
                return None
            tokens, last_refill, expires_at = entry
            if expires_at <= time.time():
                del self._buckets[key]
                return None
            return tokens, last_refill

    async def set_bucket(
        self, key: str, tokens: float, last_refill: float, ttl_seconds: float
    ) -> None:
        async with self._lock:
            self._buckets[key] = (tokens, last_refill, time.time() + ttl_seconds)

    async def increment(self, key: str, ttl_seconds: int) -> int:
        async with self._lock:
            now = time.time()
            entry = self._counters.get(key)
            if entry is None or entry[1] <= now:
                self._counters[key] = (1, now + ttl_seconds)
                return 1
            count = entry[0] + 1
            self._counters[key] = (count, entry[1])
            return count

    async def get_count(self, key: str) -> int:
        async with self._lock:
            entry = self._counters.get(key)
            if entry is None or entry[1] <= time.time():
                return 0
            return entry[0]

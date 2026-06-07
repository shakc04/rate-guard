from __future__ import annotations

import time

from rate_guard._core import (
    evaluate_token_bucket,
    require_positive,
    token_bucket_ttl,
)
from rate_guard.base import AsyncRateLimiter, RateLimitResult
from rate_guard.store.async_base import AsyncRateLimiterStore


class AsyncTokenBucket(AsyncRateLimiter):
    def __init__(
        self, capacity: int, refill_rate: float, store: AsyncRateLimiterStore
    ) -> None:
        require_positive("capacity", capacity)
        require_positive("refill_rate", refill_rate)
        self._capacity = capacity
        self._refill_rate = refill_rate
        self._store = store

    async def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        now = time.time()
        state = await self._store.get_bucket(key)
        allowed, new_balance, result = evaluate_token_bucket(
            self._capacity, self._refill_rate, state, now
        )
        await self._store.set_bucket(
            key, new_balance, now, token_bucket_ttl(self._capacity, self._refill_rate)
        )
        return allowed, result

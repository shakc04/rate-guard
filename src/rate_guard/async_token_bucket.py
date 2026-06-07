from __future__ import annotations

import time

from rate_guard._core import (
    evaluate_token_bucket,
    namespaced_key,
    require_positive,
    token_bucket_ttl,
)
from rate_guard.base import AsyncRateLimiter, RateLimitResult
from rate_guard.store.async_base import AsyncRateLimiterStore


class AsyncTokenBucket(AsyncRateLimiter):
    def __init__(
        self,
        capacity: int,
        refill_rate: float,
        store: AsyncRateLimiterStore,
        namespace: str = "",
    ) -> None:
        require_positive("capacity", capacity)
        require_positive("refill_rate", refill_rate)
        self._capacity = capacity
        self._refill_rate = refill_rate
        self._store = store
        self._namespace = namespace

    async def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        now = time.time()
        store_key = namespaced_key(self._namespace, key)
        state = await self._store.get_bucket(store_key)
        allowed, new_balance, result = evaluate_token_bucket(
            self._capacity, self._refill_rate, state, now
        )
        await self._store.set_bucket(
            store_key,
            new_balance,
            now,
            token_bucket_ttl(self._capacity, self._refill_rate),
        )
        return allowed, result

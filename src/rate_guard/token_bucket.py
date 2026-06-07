from __future__ import annotations

import time

from rate_guard._core import (
    evaluate_token_bucket,
    namespaced_key,
    require_positive,
    token_bucket_ttl,
)
from rate_guard.base import RateLimiter, RateLimitResult
from rate_guard.store.base import RateLimiterStore


class TokenBucket(RateLimiter):
    def __init__(
        self,
        capacity: int,
        refill_rate: float,
        store: RateLimiterStore,
        namespace: str = "",
    ) -> None:
        require_positive("capacity", capacity)
        require_positive("refill_rate", refill_rate)
        super().__init__(store)
        self._capacity = capacity
        self._refill_rate = refill_rate
        self._namespace = namespace

    def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        now = time.time()
        store_key = namespaced_key(self._namespace, key)
        state = self._store.get_bucket(store_key)
        allowed, new_balance, result = evaluate_token_bucket(
            self._capacity, self._refill_rate, state, now
        )
        self._store.set_bucket(
            store_key,
            new_balance,
            now,
            token_bucket_ttl(self._capacity, self._refill_rate),
        )
        return allowed, result

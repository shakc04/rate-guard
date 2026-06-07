from __future__ import annotations

import time

from rate_guard._core import (
    evaluate_token_bucket,
    require_positive,
    token_bucket_ttl,
)
from rate_guard.base import RateLimiter, RateLimitResult
from rate_guard.store.base import RateLimiterStore


class TokenBucket(RateLimiter):
    def __init__(
        self, capacity: int, refill_rate: float, store: RateLimiterStore
    ) -> None:
        require_positive("capacity", capacity)
        require_positive("refill_rate", refill_rate)
        super().__init__(store)
        self._capacity = capacity
        self._refill_rate = refill_rate

    def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        now = time.time()
        state = self._store.get_bucket(key)
        allowed, new_balance, result = evaluate_token_bucket(
            self._capacity, self._refill_rate, state, now
        )
        self._store.set_bucket(
            key, new_balance, now, token_bucket_ttl(self._capacity, self._refill_rate)
        )
        return allowed, result

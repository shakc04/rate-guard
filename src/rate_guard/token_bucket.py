from __future__ import annotations

import time

from rate_guard.base import RateLimiter, RateLimitResult
from rate_guard.store.base import RateLimiterStore


class TokenBucket(RateLimiter):
    def __init__(
        self, capacity: int, refill_rate: float, store: RateLimiterStore
    ) -> None:
        if capacity <= 0:
            raise ValueError(f"capacity must be positive, got {capacity}")
        if refill_rate <= 0:
            raise ValueError(f"refill_rate must be positive, got {refill_rate}")
        super().__init__(store)
        self._capacity = capacity
        self._refill_rate = refill_rate

    def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        now = time.time()
        state = self._store.get_bucket(key)
        if state is None:
            tokens_available = float(self._capacity)
        else:
            stored_tokens, last_refill = state
            elapsed = now - last_refill
            # min() caps refill at capacity; without it a long idle period would
            # let the balance grow unbounded and permit a burst far above the
            # configured ceiling.
            tokens_available = min(
                float(self._capacity),
                stored_tokens + elapsed * self._refill_rate,
            )

        allowed = tokens_available >= 1.0
        if allowed:
            tokens_available -= 1.0

        ttl_seconds = self._capacity / self._refill_rate
        self._store.set_bucket(key, tokens_available, now, ttl_seconds)

        # A fractional balance of 2.9 permits two more whole requests, not three,
        # so the reported remaining floors rather than rounds.
        tokens_remaining = int(tokens_available)
        seconds_to_full = (self._capacity - tokens_available) / self._refill_rate
        result: RateLimitResult = {
            "limit": self._capacity,
            "remaining": tokens_remaining,
            "reset_at": now + seconds_to_full,
        }
        return allowed, result

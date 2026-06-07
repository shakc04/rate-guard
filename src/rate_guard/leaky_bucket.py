from __future__ import annotations

import math
import time

from rate_guard._core import namespaced_key
from rate_guard.base import RateLimiter, RateLimitResult
from rate_guard.store.base import RateLimiterStore


class LeakyBucket(RateLimiter):
    # Token bucket and leaky bucket diverge in how they treat a burst. A token
    # bucket accumulates allowance while idle and lets a caller spend all of it
    # at once, so a burst of up to capacity passes through back to back and the
    # momentary output rate exceeds the configured rate. A leaky bucket instead
    # models a queue that drains at a fixed drain_rate: arrivals raise the queue
    # depth, the queue lowers only at drain_rate, and the long run admission rate
    # can never exceed drain_rate no matter how the arrivals are clustered. The
    # depth still absorbs a burst up to capacity, but it does not hand back saved
    # allowance the way refilled tokens do, so the output stays smooth.
    def __init__(
        self,
        capacity: int,
        drain_rate: float,
        store: RateLimiterStore,
        namespace: str = "",
    ) -> None:
        if capacity <= 0:
            raise ValueError(f"capacity must be positive, got {capacity}")
        if drain_rate <= 0:
            raise ValueError(f"drain_rate must be positive, got {drain_rate}")
        super().__init__(store)
        self._capacity = capacity
        self._drain_rate = drain_rate
        self._namespace = namespace

    def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        now = time.time()
        store_key = namespaced_key(self._namespace, key)
        state = self._store.get_bucket(store_key)
        if state is None:
            queue_depth = 0.0
        else:
            stored_depth, last_update = state
            drained = (now - last_update) * self._drain_rate
            queue_depth = max(0.0, stored_depth - drained)

        allowed = queue_depth + 1.0 <= self._capacity
        if allowed:
            queue_depth += 1.0

        ttl_seconds = self._capacity / self._drain_rate
        self._store.set_bucket(store_key, queue_depth, now, ttl_seconds)

        # A partially filled slot still occupies the queue, so the depth is
        # rounded up before reporting how many slots remain free.
        occupied = math.ceil(queue_depth)
        seconds_to_empty = queue_depth / self._drain_rate
        result: RateLimitResult = {
            "limit": self._capacity,
            "remaining": max(0, self._capacity - occupied),
            "reset_at": now + seconds_to_empty,
        }
        return allowed, result

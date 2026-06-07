from __future__ import annotations

from abc import ABC, abstractmethod


class RateLimiterStore(ABC):
    """Storage backend for rate limiter state.

    Two state shapes are supported. A bucket is a pair of floats (token balance
    and the timestamp it was last refilled) used by the token bucket. A counter
    is an integer with an expiry used by the sliding window. Algorithms own the
    rate limiting math; the store only persists these shapes and guarantees the
    atomicity documented on each method.
    """

    @abstractmethod
    def get_bucket(self, key: str) -> tuple[float, float] | None:
        ...

    @abstractmethod
    def set_bucket(
        self, key: str, tokens: float, last_refill: float, ttl_seconds: float
    ) -> None:
        ...

    @abstractmethod
    def increment(self, key: str, ttl_seconds: int) -> int:
        """Increment the counter at key and return the new value.

        The expiry is (re)applied on every call so the counter cannot outlive
        its window. Implementations must perform the increment and expiry as a
        single atomic step.
        """

    @abstractmethod
    def get_count(self, key: str) -> int:
        ...

from __future__ import annotations

from abc import ABC, abstractmethod


class AsyncRateLimiterStore(ABC):
    """Coroutine version of RateLimiterStore.

    The contract matches the synchronous store exactly; only the call shape
    differs, every method is awaitable so a backend can perform real network
    I/O without blocking the event loop.
    """

    @abstractmethod
    async def get_bucket(self, key: str) -> tuple[float, float] | None:
        ...

    @abstractmethod
    async def set_bucket(
        self, key: str, tokens: float, last_refill: float, ttl_seconds: float
    ) -> None:
        ...

    @abstractmethod
    async def increment(self, key: str, ttl_seconds: int) -> int:
        ...

    @abstractmethod
    async def get_count(self, key: str) -> int:
        ...

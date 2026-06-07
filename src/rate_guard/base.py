from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TypedDict

from rate_guard.store.base import RateLimiterStore


class RateLimitResult(TypedDict):
    limit: int
    remaining: int
    reset_at: float


class RateLimiter(ABC):
    def __init__(self, store: RateLimiterStore) -> None:
        self._store = store

    @abstractmethod
    def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        """Decide whether a request under key may proceed.

        Returns the decision and the limit state observed while making it. The
        call records the attempt, so two calls with the same key are not
        independent reads.
        """


class AsyncRateLimiter(ABC):
    @abstractmethod
    async def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        ...

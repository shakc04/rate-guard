from __future__ import annotations

from rate_guard.base import RateLimiter, RateLimitResult


class CompositeLimiter(RateLimiter):
    def __init__(self, limiters: list[RateLimiter]) -> None:
        if not limiters:
            raise ValueError("limiters must not be empty")
        self._limiters = limiters

    def is_allowed(self, key: str) -> tuple[bool, RateLimitResult]:
        # Each is_allowed call records an attempt against its limiter, so the
        # chain stops at the first rejection instead of collecting every result.
        # If a per-second limiter rejects, consulting the per-day limiter behind
        # it would spend a day's slot on a request that is already refused, which
        # would let a burst against the fast limiter drain the slow one. Checking
        # in order and returning early keeps each limiter charged only for
        # requests that reached it.
        observed: list[RateLimitResult] = []
        for limiter in self._limiters:
            allowed, result = limiter.is_allowed(key)
            observed.append(result)
            if not allowed:
                return False, _most_restrictive(observed)
        return True, _most_restrictive(observed)


def _most_restrictive(results: list[RateLimitResult]) -> RateLimitResult:
    return min(results, key=lambda result: result["remaining"])

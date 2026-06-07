from __future__ import annotations

import math

from rate_guard.base import RateLimitResult


def require_positive(name: str, value: float) -> None:
    if value <= 0:
        raise ValueError(f"{name} must be positive, got {value}")


def namespaced_key(namespace: str, key: str) -> str:
    # An empty namespace leaves the store key untouched, so a lone limiter writes
    # the same key it always has. A set namespace prefixes the key, which is what
    # lets two limiters of the same algorithm share a store and a caller key
    # without writing over each other's state inside a composite.
    return f"{namespace}:{key}" if namespace else key


def token_bucket_ttl(capacity: int, refill_rate: float) -> float:
    return capacity / refill_rate


def evaluate_token_bucket(
    capacity: int,
    refill_rate: float,
    state: tuple[float, float] | None,
    now: float,
) -> tuple[bool, float, RateLimitResult]:
    if state is None:
        tokens_available = float(capacity)
    else:
        stored_tokens, last_refill = state
        elapsed = now - last_refill
        # min() caps refill at capacity; without it a long idle period would let
        # the balance grow unbounded and permit a burst far above the configured
        # ceiling.
        tokens_available = min(float(capacity), stored_tokens + elapsed * refill_rate)

    allowed = tokens_available >= 1.0
    if allowed:
        tokens_available -= 1.0

    # A fractional balance of 2.9 permits two more whole requests, not three, so
    # the reported remaining floors rather than rounds.
    tokens_remaining = int(tokens_available)
    seconds_to_full = (capacity - tokens_available) / refill_rate
    result: RateLimitResult = {
        "limit": capacity,
        "remaining": tokens_remaining,
        "reset_at": now + seconds_to_full,
    }
    return allowed, tokens_available, result


def sliding_window_keys(
    key: str, window_seconds: int, now: float
) -> tuple[str, str, float]:
    window_start = math.floor(now / window_seconds) * window_seconds
    current_key = f"{key}:{int(window_start)}"
    previous_key = f"{key}:{int(window_start - window_seconds)}"
    return current_key, previous_key, window_start


def evaluate_sliding_window(
    limit: int,
    window_seconds: int,
    current_count: int,
    previous_count: int,
    now: float,
    window_start: float,
) -> tuple[bool, RateLimitResult]:
    elapsed_in_window = now - window_start
    # The previous window's weight decays linearly across the current window. At
    # the exact boundary (elapsed_in_window == 0) it counts in full; by the moment
    # the current window ends it counts for nothing. This is what makes the
    # estimate slide rather than reset in steps at each window edge.
    previous_weight = 1.0 - (elapsed_in_window / window_seconds)
    estimated = previous_count * previous_weight + current_count
    allowed = estimated <= limit

    result: RateLimitResult = {
        "limit": limit,
        "remaining": max(0, limit - math.ceil(estimated)),
        "reset_at": float(window_start + window_seconds),
    }
    return allowed, result

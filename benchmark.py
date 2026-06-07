from __future__ import annotations

import time

from rate_guard import LeakyBucket, MemoryStore, SlidingWindow, TokenBucket
from rate_guard.base import RateLimiter

ITERATIONS = 10_000


def _measure(limiter: RateLimiter, key: str) -> list[int]:
    latencies_ns = []
    for _ in range(ITERATIONS):
        start = time.perf_counter_ns()
        limiter.is_allowed(key)
        latencies_ns.append(time.perf_counter_ns() - start)
    return latencies_ns


def _mean_ns(latencies_ns: list[int]) -> float:
    return sum(latencies_ns) / len(latencies_ns)


def _percentile_ns(latencies_ns: list[int], fraction: float) -> int:
    ordered = sorted(latencies_ns)
    # Nearest-rank percentile; index is clamped so the top fraction never reads
    # past the end of the sample.
    rank = max(0, min(len(ordered) - 1, round(fraction * len(ordered)) - 1))
    return ordered[rank]


def _build_cases() -> list[tuple[str, RateLimiter]]:
    return [
        (
            "token bucket",
            TokenBucket(capacity=ITERATIONS, refill_rate=1.0, store=MemoryStore()),
        ),
        (
            "sliding window",
            SlidingWindow(limit=ITERATIONS, window_seconds=60, store=MemoryStore()),
        ),
        (
            "leaky bucket",
            LeakyBucket(capacity=ITERATIONS, drain_rate=1.0, store=MemoryStore()),
        ),
    ]


def main() -> None:
    rows = []
    for name, limiter in _build_cases():
        latencies_ns = _measure(limiter, "benchmark-key")
        rows.append(
            (
                name,
                _mean_ns(latencies_ns) / 1000,
                _percentile_ns(latencies_ns, 0.99) / 1000,
            )
        )

    print(f"{ITERATIONS} is_allowed() calls per algorithm, MemoryStore backend")
    print(f"{'algorithm':<16}{'mean (us)':>12}{'p99 (us)':>12}")
    print("-" * 40)
    for name, mean_us, p99_us in rows:
        print(f"{name:<16}{mean_us:>12.2f}{p99_us:>12.2f}")


if __name__ == "__main__":
    main()

# rate-guard

rate-guard limits how often a caller may perform an action, keyed by anything you
choose such as a user id, an API key, or a client IP, and it offers three
algorithms that differ in how they treat traffic arriving faster than the
configured rate. A token bucket refills at a steady rate and lets a caller spend
saved-up allowance all at once, so it tolerates short bursts above the nominal rate
as long as the long run average stays within bounds. A sliding window counter
measures recent usage against a moving interval and does not grant that saved-up
allowance, so it holds closer to the configured rate at interval boundaries and
rejects bursts that a token bucket would permit. A leaky bucket models a queue that
drains at a fixed rate, so it admits a burst only up to the depth of the queue and
then meters the long run admission rate to the drain rate regardless of how the
arrivals are clustered. Choose the token bucket when occasional bursts are
acceptable and the average matters most, choose the sliding window when the rate
must hold at every point in the interval, and choose the leaky bucket when the
output must stay smooth even though arrivals are uneven.

The algorithms contain the limiting logic and read and write their state through a
storage backend, which keeps the limiting math independent of where the state
lives. Two synchronous backends are included, an in-memory store for a single
process and a Redis store for state shared across processes, and each has an
asynchronous counterpart for code that runs on an event loop. The asynchronous
limiters delegate to the same internal functions as the synchronous ones, so the
two share one implementation of each algorithm and differ only in how they reach
the store.

## Installation

```
pip install rate-guard
```

## Usage

Token bucket. Capacity is the most tokens the bucket holds, and refill_rate is how
many tokens return per second. Each allowed request spends one token.

```python
from rate_guard import TokenBucket, MemoryStore

limiter = TokenBucket(capacity=10, refill_rate=2.0, store=MemoryStore())

allowed, state = limiter.is_allowed("user:42")
if allowed:
    handle_request()
else:
    retry_after = state["reset_at"]
```

Sliding window. limit is the most requests allowed across any window, and
window_seconds is the length of that window.

```python
from rate_guard import SlidingWindow, RedisStore
import redis

store = RedisStore(redis.Redis.from_url("redis://localhost:6379"))
limiter = SlidingWindow(limit=100, window_seconds=60, store=store)

allowed, state = limiter.is_allowed("ip:203.0.113.7")
```

Leaky bucket. Capacity is the maximum queue depth, and drain_rate is how many
queued requests clear per second. A request that arrives when the queue is full is
refused at once rather than made to wait.

```python
from rate_guard import LeakyBucket, MemoryStore

limiter = LeakyBucket(capacity=20, drain_rate=5.0, store=MemoryStore())

allowed, state = limiter.is_allowed("user:42")
```

Composite limiter. A CompositeLimiter chains several limiters and applies them in
order, it returns the moment one of them refuses, and it reports the most
restrictive of the results it has seen. Because it stops at the first refusal, a
request blocked by an early limiter never reaches the limiters behind it and so
does not draw down their allowance. When several limiters share a store and a
caller key, give each one a distinct namespace so their stored counts stay
separate, which is what lets two limiters of the same algorithm, such as a per
second window and a per day window, sit in the same chain without overwriting each
other.

```python
from rate_guard import CompositeLimiter, SlidingWindow, MemoryStore

store = MemoryStore()
per_second = SlidingWindow(limit=5, window_seconds=1, store=store, namespace="sec")
per_day = SlidingWindow(limit=10_000, window_seconds=86_400, store=store, namespace="day")
limiter = CompositeLimiter([per_second, per_day])

allowed, state = limiter.is_allowed("user:42")
```

Async. The async limiters take an async store and are awaited rather than called.

```python
import asyncio
from rate_guard import AsyncTokenBucket, AsyncMemoryStore

async def main():
    limiter = AsyncTokenBucket(capacity=10, refill_rate=2.0, store=AsyncMemoryStore())
    allowed, state = await limiter.is_allowed("user:42")

asyncio.run(main())
```

## Testing

The synchronous suite runs against MemoryStore rather than Redis. MemoryStore
exists so the limiting logic can be exercised in process with no network and no
running server, which keeps the tests fast and deterministic. The Redis backends
are covered separately by fakeredis, which runs the Redis command set in process so
the transaction paths execute in continuous integration with no Redis server, and
fakeredis stays a development dependency because the production code reaches a real
server through redis-py and never imports it. Time is controlled with freezegun,
the suite freezes the clock and advances it explicitly to test token refill, queue
drain, and window rollover, so there are no real sleep calls and a refill-after-wait
test completes instantly. The async tests drive their coroutines through
asyncio.run, so the suite needs no extra plugin to run them. Run the suite with
`pytest`, coverage is reported on the rate_guard package and the run fails below 90
percent.

# rate-guard

rate-guard limits how often a caller may perform an action, keyed by anything you
choose such as a user id, an API key, or a client IP. It ships two algorithms with
different behavior at the edges of the limit. A token bucket refills at a steady
rate and lets a caller spend saved-up allowance all at once, so it tolerates short
bursts above the nominal rate as long as the long-run average stays within bounds.
A sliding window counter measures recent usage against a moving interval and does
not grant that saved-up allowance, so it holds closer to the configured rate at
interval boundaries and rejects bursts that a token bucket would permit. Choose the
token bucket when occasional bursts are acceptable and the average matters most.
Choose the sliding window when the rate must hold at every point in time.

The algorithms contain the limiting logic and read and write their state through a
storage backend. Two backends are included: an in-memory store and a Redis store
for sharing state across processes.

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
print(state["remaining"], "requests left until", state["reset_at"])
```

## Testing

The test suite runs against MemoryStore rather than Redis. MemoryStore exists so the
limiting logic can be exercised in process with no network and no running server,
which keeps the tests fast and deterministic. Time is controlled with freezegun: the
suite freezes the clock and advances it explicitly to test token refill and window
rollover, so there are no real sleep calls and a refill-after-wait test completes
instantly. Run the suite with `pytest`; coverage is reported on the rate_guard
package and the run fails below 85 percent.

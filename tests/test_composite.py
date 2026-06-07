import pytest
from freezegun import freeze_time

from rate_guard import CompositeLimiter, MemoryStore, SlidingWindow, TokenBucket


def test_rejects_empty_chain():
    with pytest.raises(ValueError, match="limiters must not be empty"):
        CompositeLimiter([])


def test_passes_when_every_limiter_allows():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00"):
        per_second = TokenBucket(capacity=5, refill_rate=1.0, store=store)
        per_minute = SlidingWindow(limit=20, window_seconds=60, store=store)
        composite = CompositeLimiter([per_second, per_minute])

        allowed, state = composite.is_allowed("user")
        assert allowed is True
        # The reported state is the tighter of the two, the token bucket with
        # four left rather than the window with nineteen.
        assert state["remaining"] == 4


def test_fails_on_second_limiter_and_reports_it():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00"):
        per_second = TokenBucket(capacity=10, refill_rate=1.0, store=store)
        per_minute = SlidingWindow(limit=2, window_seconds=60, store=store)
        composite = CompositeLimiter([per_second, per_minute])

        assert composite.is_allowed("user")[0] is True
        assert composite.is_allowed("user")[0] is True

        allowed, state = composite.is_allowed("user")
        assert allowed is False
        assert state["remaining"] == 0


def test_first_rejection_does_not_consume_later_limiters():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00"):
        strict = TokenBucket(capacity=1, refill_rate=1.0, store=store)
        spacious = SlidingWindow(limit=100, window_seconds=60, store=store)
        composite = CompositeLimiter([strict, spacious])

        assert composite.is_allowed("user")[0] is True

        # strict is now empty, so the next composite call is refused before
        # spacious is consulted.
        assert composite.is_allowed("user")[0] is False

        # spacious was charged once, by the first composite call only. A direct
        # call now reads ninety-eight left, which proves the refused request did
        # not reach it.
        _, spacious_state = spacious.is_allowed("user")
        assert spacious_state["remaining"] == 98

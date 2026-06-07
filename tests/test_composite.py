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


def test_same_family_windows_do_not_collide_when_composed():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00"):
        first = SlidingWindow(
            limit=3, window_seconds=60, store=store, namespace="first"
        )
        second = SlidingWindow(
            limit=3, window_seconds=60, store=store, namespace="second"
        )
        composite = CompositeLimiter([first, second])

        # Both limiters share the store and the caller key. If their counts ran
        # together the chain would refuse on the second call, when the shared
        # count reached four. With separate namespaces each holds its own count
        # of three, so three calls pass and the fourth is the first refusal.
        decisions = [composite.is_allowed("user")[0] for _ in range(3)]
        assert decisions == [True, True, True]
        assert composite.is_allowed("user")[0] is False


def test_same_family_buckets_do_not_collide_when_composed():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00"):
        first = TokenBucket(capacity=2, refill_rate=1.0, store=store, namespace="first")
        second = TokenBucket(
            capacity=2, refill_rate=1.0, store=store, namespace="second"
        )
        composite = CompositeLimiter([first, second])

        decisions = [composite.is_allowed("user")[0] for _ in range(2)]
        assert decisions == [True, True]
        assert composite.is_allowed("user")[0] is False


def test_namespace_isolates_limiters_sharing_a_store_and_key():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00"):
        first = TokenBucket(capacity=1, refill_rate=1.0, store=store, namespace="first")
        second = TokenBucket(
            capacity=1, refill_rate=1.0, store=store, namespace="second"
        )

        assert first.is_allowed("user")[0] is True
        assert first.is_allowed("user")[0] is False

        # second shares the store and the key but carries its own namespace, so
        # the first limiter draining its bucket leaves second untouched.
        assert second.is_allowed("user")[0] is True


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

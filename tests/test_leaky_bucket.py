import pytest
from freezegun import freeze_time

from rate_guard import LeakyBucket, MemoryStore


def test_rejects_non_positive_parameters():
    store = MemoryStore()
    with pytest.raises(ValueError, match="capacity must be positive, got 0"):
        LeakyBucket(capacity=0, drain_rate=1.0, store=store)
    with pytest.raises(ValueError, match="drain_rate must be positive, got 0"):
        LeakyBucket(capacity=5, drain_rate=0, store=store)


def test_fills_queue_then_rejects():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = LeakyBucket(capacity=3, drain_rate=1.0, store=MemoryStore())

        decisions = [limiter.is_allowed("user")[0] for _ in range(3)]
        assert decisions == [True, True, True]

        allowed, state = limiter.is_allowed("user")
        assert allowed is False
        assert state["remaining"] == 0
        assert state["limit"] == 3


def test_remaining_counts_down_as_queue_fills():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = LeakyBucket(capacity=4, drain_rate=1.0, store=MemoryStore())

        assert limiter.is_allowed("user")[1]["remaining"] == 3
        assert limiter.is_allowed("user")[1]["remaining"] == 2


def test_drains_after_waiting():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = LeakyBucket(capacity=2, drain_rate=1.0, store=store)

        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is False

        clock.tick(1.0)
        allowed, state = limiter.is_allowed("user")
        assert allowed is True
        assert state["remaining"] == 0


def test_drain_does_not_go_below_empty():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = LeakyBucket(capacity=3, drain_rate=1.0, store=store)

        assert limiter.is_allowed("user")[0] is True

        clock.tick(3600)
        _, state = limiter.is_allowed("user")
        assert state["remaining"] == 2


def test_fractional_drain_rate():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = LeakyBucket(capacity=1, drain_rate=0.5, store=store)

        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is False

        clock.tick(1.0)
        assert limiter.is_allowed("user")[0] is False

        clock.tick(1.0)
        assert limiter.is_allowed("user")[0] is True


def test_keys_are_independent():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = LeakyBucket(capacity=1, drain_rate=1.0, store=MemoryStore())

        assert limiter.is_allowed("a")[0] is True
        assert limiter.is_allowed("a")[0] is False
        assert limiter.is_allowed("b")[0] is True

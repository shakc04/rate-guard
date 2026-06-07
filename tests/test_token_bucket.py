import pytest
from freezegun import freeze_time

from rate_guard import MemoryStore, TokenBucket


def test_rejects_non_positive_parameters():
    store = MemoryStore()
    with pytest.raises(ValueError, match="capacity must be positive, got 0"):
        TokenBucket(capacity=0, refill_rate=1.0, store=store)
    with pytest.raises(ValueError, match="refill_rate must be positive, got 0"):
        TokenBucket(capacity=5, refill_rate=0, store=store)


def test_allows_up_to_capacity_then_blocks():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = TokenBucket(capacity=3, refill_rate=1.0, store=MemoryStore())

        decisions = [limiter.is_allowed("user")[0] for _ in range(3)]
        assert decisions == [True, True, True]

        allowed, state = limiter.is_allowed("user")
        assert allowed is False
        assert state["remaining"] == 0
        assert state["limit"] == 3


def test_remaining_counts_down_from_capacity():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = TokenBucket(capacity=5, refill_rate=1.0, store=MemoryStore())

        _, first = limiter.is_allowed("user")
        assert first["remaining"] == 4

        _, second = limiter.is_allowed("user")
        assert second["remaining"] == 3


def test_refills_after_waiting():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = TokenBucket(capacity=2, refill_rate=1.0, store=store)

        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is False

        clock.tick(1.0)
        allowed, state = limiter.is_allowed("user")
        assert allowed is True
        assert state["remaining"] == 0


def test_refill_does_not_exceed_capacity():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = TokenBucket(capacity=3, refill_rate=1.0, store=store)

        assert limiter.is_allowed("user")[0] is True

        clock.tick(3600)
        _, state = limiter.is_allowed("user")
        assert state["remaining"] == 2


def test_fractional_refill_rate():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = TokenBucket(capacity=1, refill_rate=0.5, store=store)

        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is False

        clock.tick(1.0)
        assert limiter.is_allowed("user")[0] is False

        clock.tick(1.0)
        assert limiter.is_allowed("user")[0] is True


def test_keys_are_independent():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = TokenBucket(capacity=1, refill_rate=1.0, store=MemoryStore())

        assert limiter.is_allowed("a")[0] is True
        assert limiter.is_allowed("a")[0] is False
        assert limiter.is_allowed("b")[0] is True

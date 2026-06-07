import pytest
from freezegun import freeze_time

from rate_guard import MemoryStore, SlidingWindow

# 2026-01-01 00:00:00 UTC is an exact multiple of 60, so each freeze below starts
# aligned to a window boundary and the boundary math is easy to reason about.


def test_rejects_non_positive_parameters():
    store = MemoryStore()
    with pytest.raises(ValueError, match="limit must be positive, got 0"):
        SlidingWindow(limit=0, window_seconds=60, store=store)
    with pytest.raises(ValueError, match="window_seconds must be positive, got 0"):
        SlidingWindow(limit=10, window_seconds=0, store=store)


def test_allows_up_to_limit_then_blocks():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = SlidingWindow(limit=5, window_seconds=60, store=MemoryStore())

        decisions = [limiter.is_allowed("user")[0] for _ in range(5)]
        assert decisions == [True, True, True, True, True]

        allowed, state = limiter.is_allowed("user")
        assert allowed is False
        assert state["remaining"] == 0
        assert state["limit"] == 5


def test_remaining_counts_down():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = SlidingWindow(limit=4, window_seconds=60, store=MemoryStore())

        assert limiter.is_allowed("user")[1]["remaining"] == 3
        assert limiter.is_allowed("user")[1]["remaining"] == 2


def test_previous_window_counts_fully_at_the_boundary():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = SlidingWindow(limit=5, window_seconds=10, store=store)

        for _ in range(3):
            assert limiter.is_allowed("user")[0] is True

        # Step to the exact start of the next window. The previous window still
        # holds 3 requests at full weight, so only two more fit before the
        # estimate reaches the limit of 5.
        clock.tick(10)
        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is False


def test_previous_window_weight_decays_across_window():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = SlidingWindow(limit=5, window_seconds=10, store=store)

        for _ in range(5):
            limiter.is_allowed("user")

        # Halfway into the next window the previous window contributes at half
        # weight: 5 * 0.5 rounds up to 3, leaving room for two requests.
        clock.tick(15)
        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is False


def test_window_fully_resets_after_two_windows():
    store = MemoryStore()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = SlidingWindow(limit=2, window_seconds=10, store=store)

        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is False

        clock.tick(20)
        assert limiter.is_allowed("user")[0] is True


def test_keys_are_independent():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = SlidingWindow(limit=2, window_seconds=60, store=MemoryStore())

        assert limiter.is_allowed("a")[0] is True
        assert limiter.is_allowed("a")[0] is True
        assert limiter.is_allowed("a")[0] is False

        assert limiter.is_allowed("b")[0] is True
        assert limiter.is_allowed("b")[0] is True
        assert limiter.is_allowed("b")[0] is False

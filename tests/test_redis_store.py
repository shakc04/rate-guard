import asyncio

from fakeredis import FakeAsyncRedis, FakeStrictRedis
from freezegun import freeze_time

from rate_guard import (
    AsyncSlidingWindow,
    AsyncTokenBucket,
    SlidingWindow,
    TokenBucket,
)
from rate_guard.store.async_redis import AsyncRedisStore
from rate_guard.store.redis_store import RedisStore


def _redis_store() -> RedisStore:
    return RedisStore(FakeStrictRedis())


def test_token_bucket_allows_to_capacity_then_blocks():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = TokenBucket(capacity=3, refill_rate=1.0, store=_redis_store())

        decisions = [limiter.is_allowed("user")[0] for _ in range(3)]
        assert decisions == [True, True, True]
        assert limiter.is_allowed("user")[0] is False


def test_token_bucket_refills_after_waiting():
    store = _redis_store()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = TokenBucket(capacity=2, refill_rate=1.0, store=store)

        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is False

        clock.tick(1.0)
        assert limiter.is_allowed("user")[0] is True


def test_token_bucket_caps_refill_at_capacity():
    store = _redis_store()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = TokenBucket(capacity=3, refill_rate=1.0, store=store)

        assert limiter.is_allowed("user")[0] is True
        clock.tick(3600)
        _, state = limiter.is_allowed("user")
        assert state["remaining"] == 2


def test_sliding_window_allows_to_limit_then_blocks():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = SlidingWindow(limit=5, window_seconds=60, store=_redis_store())

        decisions = [limiter.is_allowed("user")[0] for _ in range(5)]
        assert decisions == [True, True, True, True, True]
        assert limiter.is_allowed("user")[0] is False


def test_sliding_window_previous_window_counts_at_boundary():
    store = _redis_store()
    with freeze_time("2026-01-01 00:00:00") as clock:
        limiter = SlidingWindow(limit=5, window_seconds=10, store=store)

        for _ in range(3):
            assert limiter.is_allowed("user")[0] is True

        clock.tick(10)
        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is True
        assert limiter.is_allowed("user")[0] is False


def test_sliding_window_keys_are_independent():
    with freeze_time("2026-01-01 00:00:00"):
        limiter = SlidingWindow(limit=2, window_seconds=60, store=_redis_store())

        assert limiter.is_allowed("a")[0] is True
        assert limiter.is_allowed("a")[0] is True
        assert limiter.is_allowed("a")[0] is False
        assert limiter.is_allowed("b")[0] is True


def test_async_token_bucket_against_fake_redis():
    async def scenario() -> None:
        store = AsyncRedisStore(FakeAsyncRedis())
        with freeze_time("2026-01-01 00:00:00") as clock:
            limiter = AsyncTokenBucket(capacity=2, refill_rate=1.0, store=store)
            assert (await limiter.is_allowed("user"))[0] is True
            assert (await limiter.is_allowed("user"))[0] is True
            assert (await limiter.is_allowed("user"))[0] is False
            clock.tick(1.0)
            assert (await limiter.is_allowed("user"))[0] is True

    asyncio.run(scenario())


def test_async_sliding_window_against_fake_redis():
    async def scenario() -> None:
        store = AsyncRedisStore(FakeAsyncRedis())
        with freeze_time("2026-01-01 00:00:00"):
            limiter = AsyncSlidingWindow(limit=3, window_seconds=60, store=store)
            decisions = [(await limiter.is_allowed("user"))[0] for _ in range(3)]
            assert decisions == [True, True, True]
            assert (await limiter.is_allowed("user"))[0] is False

    asyncio.run(scenario())

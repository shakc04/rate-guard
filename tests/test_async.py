import asyncio

from freezegun import freeze_time

from rate_guard import AsyncMemoryStore, AsyncSlidingWindow, AsyncTokenBucket


def test_async_token_bucket_normal_flow():
    async def scenario() -> None:
        with freeze_time("2026-01-01 00:00:00"):
            limiter = AsyncTokenBucket(
                capacity=3, refill_rate=1.0, store=AsyncMemoryStore()
            )
            decisions = [(await limiter.is_allowed("user"))[0] for _ in range(3)]
            assert decisions == [True, True, True]
            allowed, state = await limiter.is_allowed("user")
            assert allowed is False
            assert state["remaining"] == 0

    asyncio.run(scenario())


def test_async_token_bucket_refills_after_waiting():
    async def scenario() -> None:
        store = AsyncMemoryStore()
        with freeze_time("2026-01-01 00:00:00") as clock:
            limiter = AsyncTokenBucket(capacity=2, refill_rate=1.0, store=store)
            assert (await limiter.is_allowed("user"))[0] is True
            assert (await limiter.is_allowed("user"))[0] is True
            assert (await limiter.is_allowed("user"))[0] is False
            clock.tick(1.0)
            assert (await limiter.is_allowed("user"))[0] is True

    asyncio.run(scenario())


def test_async_token_bucket_respects_capacity_under_concurrency():
    async def scenario() -> None:
        store = AsyncMemoryStore()
        with freeze_time("2026-01-01 00:00:00"):
            limiter = AsyncTokenBucket(capacity=5, refill_rate=1.0, store=store)
            results = await asyncio.gather(
                *[limiter.is_allowed("shared") for _ in range(20)]
            )
        granted = sum(1 for allowed, _ in results if allowed)
        assert granted == 5

    asyncio.run(scenario())


def test_async_sliding_window_boundary():
    async def scenario() -> None:
        store = AsyncMemoryStore()
        with freeze_time("2026-01-01 00:00:00") as clock:
            limiter = AsyncSlidingWindow(limit=5, window_seconds=10, store=store)
            for _ in range(3):
                assert (await limiter.is_allowed("user"))[0] is True

            clock.tick(10)
            assert (await limiter.is_allowed("user"))[0] is True
            assert (await limiter.is_allowed("user"))[0] is True
            assert (await limiter.is_allowed("user"))[0] is False

    asyncio.run(scenario())


def test_async_sliding_window_keys_are_independent():
    async def scenario() -> None:
        store = AsyncMemoryStore()
        with freeze_time("2026-01-01 00:00:00"):
            limiter = AsyncSlidingWindow(limit=2, window_seconds=60, store=store)
            assert (await limiter.is_allowed("a"))[0] is True
            assert (await limiter.is_allowed("a"))[0] is True
            assert (await limiter.is_allowed("a"))[0] is False
            assert (await limiter.is_allowed("b"))[0] is True

    asyncio.run(scenario())

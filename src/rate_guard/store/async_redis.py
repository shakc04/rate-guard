from __future__ import annotations

from redis.asyncio import Redis

from rate_guard.store.async_base import AsyncRateLimiterStore


class AsyncRedisStore(AsyncRateLimiterStore):
    def __init__(self, client: Redis, namespace: str = "rate_guard") -> None:
        self._client = client
        self._namespace = namespace

    def _bucket_key(self, key: str) -> str:
        return f"{self._namespace}:bucket:{key}"

    def _counter_key(self, key: str) -> str:
        return f"{self._namespace}:count:{key}"

    async def get_bucket(self, key: str) -> tuple[float, float] | None:
        raw = await self._client.hgetall(self._bucket_key(key))
        if not raw:
            return None
        return float(raw[b"tokens"]), float(raw[b"last_refill"])

    async def set_bucket(
        self, key: str, tokens: float, last_refill: float, ttl_seconds: float
    ) -> None:
        redis_key = self._bucket_key(key)
        # The hash write and its expiry run in one MULTI/EXEC so a bucket is
        # never left without a ttl. A balance written without an expiry would
        # keep the key alive forever once a client goes idle and stops calling.
        async with self._client.pipeline(transaction=True) as pipe:
            pipe.hset(redis_key, mapping={"tokens": tokens, "last_refill": last_refill})
            pipe.expire(redis_key, max(1, int(ttl_seconds)))
            await pipe.execute()

    async def increment(self, key: str, ttl_seconds: int) -> int:
        redis_key = self._counter_key(key)
        # INCR and EXPIRE share a MULTI/EXEC so the counter created by the first
        # INCR is guaranteed a ttl in the same round trip. A crash between the
        # two commands would otherwise leave a counter that never expires and
        # caps the key permanently.
        async with self._client.pipeline(transaction=True) as pipe:
            pipe.incr(redis_key)
            pipe.expire(redis_key, ttl_seconds)
            count, _ = await pipe.execute()
        return int(count)

    async def get_count(self, key: str) -> int:
        value = await self._client.get(self._counter_key(key))
        return int(value) if value is not None else 0

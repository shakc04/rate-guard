from __future__ import annotations

import redis

from rate_guard.store.base import RateLimiterStore


class RedisStore(RateLimiterStore):
    def __init__(self, client: redis.Redis, namespace: str = "rate_guard") -> None:
        self._client = client
        self._namespace = namespace

    def _bucket_key(self, key: str) -> str:
        return f"{self._namespace}:bucket:{key}"

    def _counter_key(self, key: str) -> str:
        return f"{self._namespace}:count:{key}"

    def get_bucket(self, key: str) -> tuple[float, float] | None:
        raw = self._client.hgetall(self._bucket_key(key))
        if not raw:
            return None
        return float(raw[b"tokens"]), float(raw[b"last_refill"])

    def set_bucket(
        self, key: str, tokens: float, last_refill: float, ttl_seconds: float
    ) -> None:
        redis_key = self._bucket_key(key)
        # The hash write and its expiry run in one MULTI/EXEC so a bucket is
        # never left without a ttl. A balance written without an expiry would
        # keep the key alive forever once a client goes idle and stops calling.
        pipe = self._client.pipeline(transaction=True)
        pipe.hset(redis_key, mapping={"tokens": tokens, "last_refill": last_refill})
        pipe.expire(redis_key, max(1, int(ttl_seconds)))
        pipe.execute()

    def increment(self, key: str, ttl_seconds: int) -> int:
        redis_key = self._counter_key(key)
        # INCR and EXPIRE share a MULTI/EXEC so the counter created by the first
        # INCR is guaranteed a ttl in the same round trip. A crash between the
        # two commands would otherwise leave a counter that never expires and
        # caps the key permanently.
        pipe = self._client.pipeline(transaction=True)
        pipe.incr(redis_key)
        pipe.expire(redis_key, ttl_seconds)
        count, _ = pipe.execute()
        return int(count)

    def get_count(self, key: str) -> int:
        value = self._client.get(self._counter_key(key))
        return int(value) if value is not None else 0

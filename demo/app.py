from __future__ import annotations

import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from rate_guard import MemoryStore, RateLimitResult, SlidingWindow, TokenBucket
from rate_guard.store.base import RateLimiterStore


def _build_store() -> RateLimiterStore:
    redis_url = os.environ.get("RATE_GUARD_REDIS_URL")
    if redis_url:
        import redis

        from rate_guard import RedisStore

        return RedisStore(redis.Redis.from_url(redis_url))
    return MemoryStore()


store = _build_store()
burst_limiter = TokenBucket(capacity=5, refill_rate=1.0, store=store)
steady_limiter = SlidingWindow(limit=10, window_seconds=60, store=store)

app = FastAPI(title="rate-guard demo")


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "anonymous"


def _respond(allowed: bool, state: RateLimitResult) -> JSONResponse:
    headers = {
        "X-RateLimit-Limit": str(state["limit"]),
        "X-RateLimit-Remaining": str(state["remaining"]),
        "X-RateLimit-Reset": str(int(state["reset_at"])),
    }
    if allowed:
        return JSONResponse({"status": "ok"}, headers=headers)
    return JSONResponse(
        {"status": "rate limit exceeded"}, status_code=429, headers=headers
    )


@app.get("/burst")
def burst(request: Request) -> JSONResponse:
    allowed, state = burst_limiter.is_allowed(_client_key(request))
    return _respond(allowed, state)


@app.get("/steady")
def steady(request: Request) -> JSONResponse:
    allowed, state = steady_limiter.is_allowed(_client_key(request))
    return _respond(allowed, state)

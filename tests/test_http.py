import asyncio

from httpx import ASGITransport, AsyncClient

from demo.app import app


async def _drive_burst_endpoint() -> list[int]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        statuses = []
        for _ in range(7):
            response = await client.get("/burst")
            statuses.append(response.status_code)
        return statuses


def test_burst_endpoint_limits_after_capacity():
    statuses = asyncio.run(_drive_burst_endpoint())

    assert statuses[:5] == [200, 200, 200, 200, 200]
    assert statuses[5] == 429
    assert statuses[6] == 429


async def _read_headers() -> dict[str, str]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/steady")
        return dict(response.headers)


def test_rate_limit_headers_present():
    headers = asyncio.run(_read_headers())

    assert headers["x-ratelimit-limit"] == "10"
    assert "x-ratelimit-remaining" in headers
    assert "x-ratelimit-reset" in headers

import httpx
import pytest

from app.api import ratelimit
from app.config import settings

PW = "correct-horse-battery"
N = 3


@pytest.fixture(autouse=True)
def low_limit(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_RATELIMIT_MAX", N)
    monkeypatch.setattr(settings, "AUTH_RATELIMIT_WINDOW_SEC", 60)
    ratelimit.reset()
    yield
    ratelimit.reset()


async def _bad_login(c):
    return await c.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": PW}
    )


@pytest.mark.asyncio
async def test_login_rate_limited_after_n(client):
    for _ in range(N):
        assert (await _bad_login(client)).status_code == 401
    r = await _bad_login(client)
    assert r.status_code == 429
    assert r.json() == {"detail": "Too many requests"}


@pytest.mark.asyncio
async def test_register_rate_limited_after_n(client):
    for i in range(N):
        r = await client.post(
            "/api/auth/register", json={"email": f"u{i}@example.com", "password": PW}
        )
        assert r.status_code == 201
    r = await client.post(
        "/api/auth/register", json={"email": "extra@example.com", "password": PW}
    )
    assert r.status_code == 429


@pytest.mark.asyncio
async def test_rate_limit_resets(client):
    for _ in range(N + 1):
        await _bad_login(client)
    assert (await _bad_login(client)).status_code == 429
    ratelimit.reset()
    assert (await _bad_login(client)).status_code == 401


@pytest.mark.asyncio
async def test_rate_limit_window_expiry(client, monkeypatch):
    t = [1000.0]
    monkeypatch.setattr(ratelimit, "_now", lambda: t[0])
    for _ in range(N):
        await _bad_login(client)
    assert (await _bad_login(client)).status_code == 429
    t[0] += 61
    assert (await _bad_login(client)).status_code == 401


@pytest.mark.asyncio
async def test_rate_limit_per_client(app):
    # Two ASGI clients with distinct peer addresses -> distinct limiter keys.
    def mk(host):
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, client=(host, 1234)),
            base_url="http://test",
        )

    async with mk("10.0.0.1") as a, mk("10.0.0.2") as b:
        for _ in range(N + 1):
            await _bad_login(a)
        assert (await _bad_login(a)).status_code == 429
        assert (await _bad_login(b)).status_code == 401


def test_limiter_direct_keys_and_none_host():
    from fastapi import HTTPException

    for _ in range(N):
        ratelimit.check(None, "login")  # None host must not crash
    with pytest.raises(HTTPException) as ei:
        ratelimit.check(None, "login")
    assert ei.value.status_code == 429
    ratelimit.check("1.2.3.4", "login")  # other host unaffected
    ratelimit.check(None, "register")  # other route unaffected

import pytest
from sqlalchemy import delete

from app.models.user import User

PW = "correct-horse-battery"


async def _register(client, email="Me@Example.com"):
    return await client.post(
        "/api/auth/register", json={"email": email, "password": PW}
    )


@pytest.mark.asyncio
async def test_me_requires_session(client):
    r = await client.get("/api/me")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_current_user(client):
    reg = await _register(client)
    assert reg.status_code == 201
    r = await client.get("/api/me")
    assert r.status_code == 200
    body = r.json()
    assert body == reg.json()
    assert body["email"] == "me@example.com"
    assert body["pace"] == "standard"
    assert body["onboarded"] is False
    assert "password_hash" not in body


@pytest.mark.asyncio
async def test_me_after_logout_401(client):
    await _register(client)
    assert (await client.get("/api/me")).status_code == 200
    out = await client.post("/api/auth/logout")
    assert out.status_code < 400
    assert (await client.get("/api/me")).status_code == 401


@pytest.mark.asyncio
async def test_me_stale_session_user_401(client, db_session):
    await _register(client)
    assert (await client.get("/api/me")).status_code == 200
    await db_session.execute(delete(User))
    await db_session.flush()
    r = await client.get("/api/me")
    assert r.status_code == 401

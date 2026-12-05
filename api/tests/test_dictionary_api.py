"""GET /api/dictionary/lookup over the async API client."""
import uuid

import pytest

from app.models import Dictionary

PW = "correct-horse-battery"


async def _register(client):
    r = await client.post(
        "/api/auth/register",
        json={"email": f"{uuid.uuid4()}@example.com", "password": PW},
    )
    assert r.status_code == 201


async def _seed(db, word, **kw):
    db.add(Dictionary(word=word, definitions=kw.get("definitions", ["d"]), pos=kw.get("pos")))
    await db.flush()


@pytest.mark.asyncio
async def test_lookup_requires_auth(client):
    r = await client.get("/api/dictionary/lookup?q=abandon")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_lookup_found(client, db_session):
    await _seed(db_session, "abandon", pos="verb")
    await _register(client)
    r = await client.get("/api/dictionary/lookup?q=abandon")
    assert r.status_code == 200
    body = r.json()
    assert body["found"] is True and body["entry"]["word"] == "abandon"


@pytest.mark.asyncio
async def test_lookup_not_found(client):
    await _register(client)
    r = await client.get("/api/dictionary/lookup?q=zzzznotaword")
    assert r.status_code == 200
    body = r.json()
    assert body["found"] is False and body["fallback_url"].endswith("/zzzznotaword")


@pytest.mark.asyncio
async def test_lookup_lemma(client, db_session):
    await _seed(db_session, "run")
    await _register(client)
    r = await client.get("/api/dictionary/lookup?q=running")
    body = r.json()
    assert body["found"] is True and body["matched_via"] == "lemma" and body["entry"]["word"] == "run"


@pytest.mark.asyncio
async def test_lookup_requires_q(client):
    await _register(client)
    r = await client.get("/api/dictionary/lookup")
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_lookup_rejects_empty_q(client):
    await _register(client)
    r = await client.get("/api/dictionary/lookup", params={"q": ""})
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_lookup_rejects_overlong_q(client):
    await _register(client)
    r = await client.get("/api/dictionary/lookup", params={"q": "a" * 101})
    assert r.status_code == 422
    r = await client.get("/api/dictionary/lookup", params={"q": "a" * 100})
    assert r.status_code == 200

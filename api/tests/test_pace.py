import typing

import pytest

from app.api.users import PaceIn
from app.config import settings

PW = "correct-horse-battery"


async def _register(client, email="pace@example.com"):
    r = await client.post("/api/auth/register", json={"email": email, "password": PW})
    assert r.status_code == 201
    return r


@pytest.mark.asyncio
async def test_set_pace_marks_onboarded(client):
    reg = await _register(client)
    assert reg.json()["onboarded"] is False

    r = await client.patch("/api/me/pace", json={"pace": "hardcore"})
    assert r.status_code == 200
    body = r.json()
    assert body["pace"] == "hardcore"
    assert body["onboarded"] is True

    me = (await client.get("/api/me")).json()
    assert me["pace"] == "hardcore"
    assert me["onboarded"] is True


@pytest.mark.asyncio
async def test_invalid_pace_422(client):
    await _register(client)

    r = await client.patch("/api/me/pace", json={"pace": "turbo"})
    assert r.status_code == 422

    me = (await client.get("/api/me")).json()
    assert me["pace"] == "standard"
    assert me["onboarded"] is False


@pytest.mark.asyncio
async def test_pace_requires_auth_401(client):
    r = await client.patch("/api/me/pace", json={"pace": "chill"})
    assert r.status_code == 401


def test_pace_allowed_set_matches_settings():
    allowed = set(typing.get_args(PaceIn.model_fields["pace"].annotation))
    assert allowed == set(settings.NEW_PER_DAY.keys())

import pytest
from sqlalchemy import select

from app.models.user import User

PW = "correct-horse-battery"


async def _register(client, email="user@example.com", password=PW):
    return await client.post(
        "/api/auth/register", json={"email": email, "password": password}
    )


async def _users(db_session, email):
    res = await db_session.execute(select(User).where(User.email == email.lower()))
    return res.scalars().all()


@pytest.mark.asyncio
async def test_register_creates_user_and_session(client, db_session):
    r = await _register(client)
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "user@example.com"
    assert body["pace"] == "standard"
    assert body["onboarded"] is False
    assert body["id"]
    assert "session" in r.headers.get("set-cookie", "")
    users = await _users(db_session, "user@example.com")
    assert len(users) == 1
    assert users[0].password_hash.startswith("$argon2")
    assert users[0].password_hash != PW


@pytest.mark.asyncio
async def test_register_lowercases_email(client, db_session):
    r = await _register(client, "MixedCase@Example.com")
    assert r.status_code == 201
    assert r.json()["email"] == "mixedcase@example.com"
    users = await _users(db_session, "mixedcase@example.com")
    assert len(users) == 1 and users[0].email == "mixedcase@example.com"


@pytest.mark.asyncio
async def test_register_duplicate_email_409(client, db_session):
    assert (await _register(client, "dupe@example.com")).status_code == 201
    r = await _register(client, "DUPE@example.com")
    assert r.status_code == 409
    assert len(await _users(db_session, "dupe@example.com")) == 1


@pytest.mark.asyncio
async def test_login_success(client):
    await _register(client)
    assert (await client.post("/api/auth/logout")).status_code == 204
    r = await client.post(
        "/api/auth/login", json={"email": "User@Example.com", "password": PW}
    )
    assert r.status_code == 200
    assert r.json()["email"] == "user@example.com"
    assert r.json()["onboarded"] is False
    assert "session" in r.cookies or "session=" in r.headers.get("set-cookie", "")


@pytest.mark.asyncio
async def test_login_failures_identical(client):
    await _register(client)
    wrong = await client.post(
        "/api/auth/login", json={"email": "user@example.com", "password": "wrong-password"}
    )
    unknown = await client.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": PW}
    )
    assert wrong.status_code == 401
    assert unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Invalid email or password"}


@pytest.mark.asyncio
async def test_logout_204(client):
    r = await client.post("/api/auth/logout")
    assert r.status_code == 204
    assert r.content == b""


@pytest.mark.asyncio
async def test_register_duplicate_integrity_race_409(client, db_session, monkeypatch):
    """Forces the commit-time IntegrityError backstop (pre-check blinded).

    Covers: unique violation at commit -> rollback -> 409 (not 500), and the
    shared session stays usable. Does NOT cover a true concurrent race between
    two connections (the shared savepoint session serialises everything).
    """
    from app.models.user import User as U
    import uuid

    db_session.add(
        U(id=uuid.uuid4(), email="race@example.com", password_hash="x",
          pace="standard", onboarded=False)
    )
    await db_session.flush()

    real_execute = db_session.execute
    calls = {"n": 0}

    class _Empty:
        def first(self):
            return None

    async def blind_execute(stmt, *a, **kw):
        if calls["n"] == 0:  # the register pre-check SELECT
            calls["n"] += 1
            return _Empty()
        return await real_execute(stmt, *a, **kw)

    monkeypatch.setattr(db_session, "execute", blind_execute)
    r = await _register(client, "race@example.com")
    assert r.status_code == 409
    assert r.json() == {"detail": "Email already registered"}
    assert calls["n"] == 1  # pre-check really was bypassed

    monkeypatch.setattr(db_session, "execute", real_execute)
    assert (await _register(client, "after@example.com")).status_code == 201

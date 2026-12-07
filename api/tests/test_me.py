import uuid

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


# --- Reset study progress (danger zone) ---


async def _seed_review_data(client, db_session):
    """Seed a book with 2 cards; grade both, suspend one — so the user has
    reviews, review logs, points and a suspended card to wipe."""
    from app.models.book import Book, Section
    from app.models.item import Card, Item

    slug = f"reset-{uuid.uuid4()}"
    book = Book(
        id=uuid.uuid4(), slug=slug, title="R", track="collocation",
        grouping_label="Unit", importer="x", source_file="x", order=1,
    )
    sec = Section(id=uuid.uuid4(), book_id=book.id, order=1, label="Unit 1", title="U")
    db_session.add_all([book, sec])
    await db_session.flush()
    cards = []
    for i in range(2):
        item = Item(
            id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=i,
            kind="word", term=f"t{i}", payload={"definition_vi": "d"},
        )
        db_session.add(item)
        await db_session.flush()
        card = Card(id=uuid.uuid4(), item_id=item.id, template="term", order=0)
        db_session.add(card)
        await db_session.flush()
        cards.append(card)

    await _register(client, f"{uuid.uuid4()}@example.com")
    for card in cards:
        r = await client.post(
            "/api/review/grade", json={"card_id": str(card.id), "rating": 3}
        )
        assert r.status_code == 200
    r = await client.post("/api/review/suspend", json={"card_id": str(cards[0].id)})
    assert r.status_code == 200
    return slug, cards


@pytest.mark.asyncio
async def test_reset_progress_requires_exact_confirm(client, db_session):
    await _register(client)
    r = await client.post("/api/me/reset-progress", json={"confirm": "confirm"})
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_reset_progress_requires_auth(client):
    r = await client.post("/api/me/reset-progress", json={"confirm": "Confirm"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_reset_progress_clears_all_review_data(client, db_session):
    slug, cards = await _seed_review_data(client, db_session)
    # sanity: seeded state is visible
    assert (await client.get("/api/review/suspended")).json()["total"] == 1

    r = await client.post("/api/me/reset-progress", json={"confirm": "Confirm"})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["reviews_deleted"] >= 1
    assert body["logs_deleted"] >= 2
    assert body["points_removed"] >= 1

    counts = (await client.get("/api/review/counts")).json()
    assert counts["reviews_today"] == 0
    assert counts["due_now"] == 0
    suspended = (await client.get("/api/review/suspended")).json()
    assert suspended["total"] == 0
    state = (await client.get("/api/goals/current")).json()
    assert state["points_total"] == 0

    # idempotent: second reset deletes nothing
    r2 = await client.post("/api/me/reset-progress", json={"confirm": "Confirm"})
    assert r2.status_code == 200
    assert r2.json()["reviews_deleted"] == 0

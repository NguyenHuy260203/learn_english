import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.config import settings
from app.models.book import Book, Section
from app.models.item import Card, Item
from app.models.review import Review

PW = "correct-horse-battery"


async def _register(client):
    r = await client.post(
        "/api/auth/register",
        json={"email": f"{uuid.uuid4()}@example.com", "password": PW},
    )
    assert r.status_code == 201
    return uuid.UUID(r.json()["id"])


async def _seed_cards(db, n):
    book = Book(
        id=uuid.uuid4(), slug=f"b-{uuid.uuid4()}", title="B", track="collocation",
        grouping_label="Unit", importer="x", source_file="x", order=1,
    )
    sec = Section(id=uuid.uuid4(), book_id=book.id, order=1, label="Unit 1", title="U")
    db.add_all([book, sec])
    await db.flush()
    cards = []
    for i in range(n):
        item = Item(
            id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=i,
            kind="word", term=f"t{i}", payload={"definition_vi": "d"},
        )
        db.add(item)
        await db.flush()
        card = Card(id=uuid.uuid4(), item_id=item.id, template="term", order=0)
        db.add(card)
        await db.flush()
        cards.append(card)
    return cards


@pytest.mark.asyncio
async def test_counts_fresh_user(client, db_session):
    await _register(client)
    r = await client.get("/api/review/counts")
    assert r.status_code == 200
    body = r.json()
    assert body == {
        "due_now": 0,
        "new_remaining_today": settings.NEW_PER_DAY["standard"],
        "learning": 0,
        "reviews_today": 0,
        "daily_target": 10,
        "daily_met": False,
        "streak_days": 0,
    }


@pytest.mark.asyncio
async def test_counts_after_intro(client, db_session):
    cards = await _seed_cards(db_session, 3)
    await _register(client)
    for c in cards:
        r = await client.post(
            "/api/review/grade", json={"card_id": str(c.id), "rating": 3}
        )
        assert r.status_code == 200
    body = (await client.get("/api/review/counts")).json()
    # Good on a new card puts it in Learning with a near-future due: not due yet.
    assert body["new_remaining_today"] == settings.NEW_PER_DAY["standard"] - 3
    assert body["due_now"] == 0
    assert body["learning"] == 3


@pytest.mark.asyncio
async def test_counts_due_reflects_seeded_due(client, db_session):
    [card] = await _seed_cards(db_session, 1)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    db_session.add(Review(
        user_id=uid, card_id=card.id, due=now - timedelta(hours=1),
        stability=1.0, difficulty=5.0, reps=1, lapses=0, state=2,
        last_reviewed=now - timedelta(days=1),
    ))
    await db_session.flush()
    body = (await client.get("/api/review/counts")).json()
    assert body["due_now"] == 1
    assert body["learning"] == 0


@pytest.mark.asyncio
async def test_counts_requires_auth_401(client):
    r = await client.get("/api/review/counts")
    assert r.status_code == 401

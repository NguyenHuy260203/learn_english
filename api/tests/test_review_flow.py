"""End-to-end review loop over the async API client (queue -> grade -> counts)."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update

from app.config import settings
from app.models.book import Book, Section
from app.models.item import Card, Item
from app.models.review import Review

PW = "correct-horse-battery"
EXPECTED_NEW = settings.NEW_PER_DAY["standard"]


async def _register(client):
    r = await client.post(
        "/api/auth/register",
        json={"email": f"{uuid.uuid4()}@example.com", "password": PW},
    )
    assert r.status_code == 201
    return uuid.UUID(r.json()["id"])


async def _seed(db, n):
    slug = f"flow-{uuid.uuid4()}"
    book = Book(
        id=uuid.uuid4(), slug=slug, title="B", track="collocation",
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
    return slug, cards


@pytest.mark.asyncio
async def test_full_review_loop(client, db_session):
    slug, _ = await _seed(db_session, EXPECTED_NEW)
    await _register(client)

    c = (await client.get("/api/review/counts")).json()
    assert c["new_remaining_today"] == EXPECTED_NEW
    assert c["due_now"] == 0
    assert c["learning"] == 0

    q = (await client.get(f"/api/review/queue?book={slug}")).json()
    assert len(q["cards"]) == EXPECTED_NEW
    assert all(card["is_new"] is True for card in q["cards"])
    assert q["due_count"] == 0

    now = datetime.now(timezone.utc)
    for card in q["cards"]:
        r = await client.post(
            "/api/review/grade", json={"card_id": card["card_id"], "rating": 3}
        )
        assert r.status_code == 200
        body = r.json()
        assert body["is_new_introduced"] is True
        assert datetime.fromisoformat(body["due"]) > now

    c = (await client.get("/api/review/counts")).json()
    assert c["new_remaining_today"] == 0
    assert c["due_now"] == 0
    assert c["learning"] == EXPECTED_NEW

    q = (await client.get(f"/api/review/queue?book={slug}")).json()
    assert q["cards"] == []
    assert q["due_count"] == 0


@pytest.mark.asyncio
async def test_due_persists_and_resurfaces_after_reschedule(client, db_session):
    slug, [card] = await _seed(db_session, 1)
    uid = await _register(client)

    r = await client.post(
        "/api/review/grade", json={"card_id": str(card.id), "rating": 3}
    )
    assert r.status_code == 200
    body = r.json()
    row = (await db_session.execute(
        select(Review).where(Review.user_id == uid, Review.card_id == card.id)
    )).scalar_one()
    assert row.due == datetime.fromisoformat(body["due"])
    assert row.due > datetime.now(timezone.utc)
    q = (await client.get(f"/api/review/queue?book={slug}")).json()
    assert q["cards"] == []

    await db_session.execute(
        update(Review)
        .where(Review.user_id == uid, Review.card_id == card.id)
        .values(due=datetime.now(timezone.utc) - timedelta(days=1))
    )
    await db_session.flush()

    q = (await client.get(f"/api/review/queue?book={slug}")).json()
    assert q["due_count"] >= 1
    assert len(q["cards"]) == 1
    assert q["cards"][0]["card_id"] == str(card.id)
    assert q["cards"][0]["is_new"] is False


@pytest.mark.asyncio
async def test_counts_user_isolation(client, db_session, app):
    _, [card] = await _seed(db_session, 1)
    await _register(client)  # user A

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client_b:
        uid_b = await _register(client_b)
        now = datetime.now(timezone.utc)
        db_session.add(Review(
            user_id=uid_b, card_id=card.id, due=now - timedelta(minutes=5),
            stability=1.0, difficulty=5.0, reps=1, lapses=0, state=1,
            last_reviewed=now - timedelta(hours=1),
        ))
        await db_session.flush()

        a = (await client.get("/api/review/counts")).json()
        assert a["due_now"] == 0
        assert a["learning"] == 0
        b = (await client_b.get("/api/review/counts")).json()
        assert b["due_now"] == 1
        assert b["learning"] == 1

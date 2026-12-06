"""GET /api/catalog: Track -> Book -> Section tree with per-user due/new counts."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient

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


async def _book(db, *, order=0, track="collocation", label="Unit"):
    book = Book(
        id=uuid.uuid4(), slug=f"cat-{uuid.uuid4()}", title=f"B{order}", track=track,
        grouping_label=label, importer="x", source_file="x", order=order,
    )
    db.add(book)
    await db.flush()
    return book


async def _section(db, book, order, n_cards):
    sec = Section(
        id=uuid.uuid4(), book_id=book.id, order=order,
        label=f"Unit {order}", title=f"Title {order}",
    )
    db.add(sec)
    await db.flush()
    cards = []
    for i in range(n_cards):
        item = Item(
            id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=i,
            kind="word", term=f"t{order}-{i}", payload={},
        )
        db.add(item)
        await db.flush()
        card = Card(id=uuid.uuid4(), item_id=item.id, template="term", order=0)
        db.add(card)
        await db.flush()
        cards.append(card)
    return sec, cards


def _review(user_id, card, due):
    return Review(user_id=user_id, card_id=card.id, due=due)


@pytest.mark.asyncio
async def test_catalog_requires_auth(client):
    assert (await client.get("/api/catalog")).status_code == 401


@pytest.mark.asyncio
async def test_catalog_empty(client):
    await _register(client)
    r = await client.get("/api/catalog")
    assert r.status_code == 200
    assert r.json() == {"tracks": []}


@pytest.mark.asyncio
async def test_catalog_counts_due_and_new(client, db_session):
    book = await _book(db_session)
    sec2, cards2 = await _section(db_session, book, 2, 1)  # inserted first on purpose
    sec1, cards1 = await _section(db_session, book, 1, 5)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    db_session.add_all([
        _review(uid, cards1[0], now - timedelta(hours=1)),   # due
        _review(uid, cards1[1], now - timedelta(days=2)),    # due
        _review(uid, cards1[2], now + timedelta(days=3)),    # future: neither
        _review(uid, cards2[0], now - timedelta(minutes=1)),  # due
    ])
    await db_session.flush()

    body = (await client.get("/api/catalog")).json()
    assert len(body["tracks"]) == 1
    t = body["tracks"][0]
    assert t["track"] == "collocation"
    b = t["books"][0]
    assert b["id"] == str(book.id)
    assert b["slug"] == book.slug
    assert b["track"] == "collocation"
    assert b["grouping_label"] == "Unit"
    assert [s["order"] for s in b["sections"]] == [1, 2]
    s1, s2 = b["sections"]
    assert s1["id"] == str(sec1.id)
    assert (s1["label"], s1["title"]) == ("Unit 1", "Title 1")
    assert (s1["due_count"], s1["new_count"]) == (2, 2)
    assert (s2["due_count"], s2["new_count"]) == (1, 0)
    assert (b["due_count"], b["new_count"]) == (3, 2)


@pytest.mark.asyncio
async def test_catalog_per_user_isolation(client, app, db_session):
    book = await _book(db_session)
    _, cards = await _section(db_session, book, 1, 3)
    uid_a = await _register(client)
    now = datetime.now(timezone.utc)
    db_session.add_all([_review(uid_a, c, now - timedelta(hours=1)) for c in cards])
    await db_session.flush()

    a = (await client.get("/api/catalog")).json()["tracks"][0]["books"][0]
    assert (a["due_count"], a["new_count"]) == (3, 0)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client_b:
        await _register(client_b)
        b = (await client_b.get("/api/catalog")).json()["tracks"][0]["books"][0]
    assert (b["due_count"], b["new_count"]) == (0, 3)
    assert (b["sections"][0]["due_count"], b["sections"][0]["new_count"]) == (0, 3)


@pytest.mark.asyncio
async def test_catalog_grouping_label_null(client, db_session):
    book = await _book(db_session, label=None)
    await _section(db_session, book, 1, 1)
    await _register(client)
    b = (await client.get("/api/catalog")).json()["tracks"][0]["books"][0]
    assert b["grouping_label"] is None


@pytest.mark.asyncio
async def test_catalog_tracks_ordered_by_book_order(client, db_session):
    s = await _book(db_session, order=0, track="sentence")
    c1 = await _book(db_session, order=1, track="collocation")
    c2 = await _book(db_session, order=2, track="collocation")
    for b in (s, c1, c2):
        await _section(db_session, b, 1, 1)
    await _register(client)
    tracks = (await client.get("/api/catalog")).json()["tracks"]
    assert [t["track"] for t in tracks] == ["sentence", "collocation"]
    assert [b["slug"] for b in tracks[1]["books"]] == [c1.slug, c2.slug]
    assert tracks[0]["books"][0]["slug"] == s.slug

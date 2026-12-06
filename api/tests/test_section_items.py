"""GET /api/catalog/sections/{section_id}/items: cards in a section with per-user is_new."""
import uuid
from datetime import datetime, timezone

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


async def _book(db):
    book = Book(
        id=uuid.uuid4(), slug=f"si-{uuid.uuid4()}", title="B", track="collocation",
        grouping_label="Unit", importer="x", source_file="x", order=0,
    )
    db.add(book)
    await db.flush()
    return book


async def _section(db, book, order=1):
    sec = Section(
        id=uuid.uuid4(), book_id=book.id, order=order,
        label=f"Unit {order}", title=f"Title {order}",
    )
    db.add(sec)
    await db.flush()
    return sec


async def _item(db, book, sec, *, order, kind="collocation", term="t", templates):
    """Create an Item with cards; `templates` is a list of (template, order)."""
    item = Item(
        id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=order,
        kind=kind, term=term, payload={},
    )
    db.add(item)
    await db.flush()
    cards = []
    for template, c_order in templates:
        card = Card(id=uuid.uuid4(), item_id=item.id, template=template, order=c_order)
        db.add(card)
        await db.flush()
        cards.append(card)
    return item, cards


@pytest.mark.asyncio
async def test_lists_items_and_cards_ordered(client, db_session):
    book = await _book(db_session)
    sec = await _section(db_session, book)
    # Insert items/cards out of order on purpose to prove ORDER BY.
    item2, _ = await _item(db_session, book, sec, order=2, term="second",
                           templates=[("term", 0), ("example", 1)])
    item1, _ = await _item(db_session, book, sec, order=1, term="first",
                           templates=[("example", 1), ("term", 0)])
    await db_session.flush()
    await _register(client)

    body = (await client.get(f"/api/catalog/sections/{sec.id}/items")).json()
    assert body["section_id"] == str(sec.id)
    assert [it["item_id"] for it in body["items"]] == [str(item1.id), str(item2.id)]
    first = body["items"][0]
    assert (first["order"], first["kind"], first["term"]) == (1, "collocation", "first")
    assert [c["order"] for c in first["cards"]] == [0, 1]
    assert [c["template"] for c in first["cards"]] == ["term", "example"]


@pytest.mark.asyncio
async def test_is_new_reflects_user_reviews(client, db_session):
    book = await _book(db_session)
    sec = await _section(db_session, book)
    _, cards = await _item(db_session, book, sec, order=1, templates=[("term", 0), ("example", 1)])
    await db_session.flush()
    uid = await _register(client)
    db_session.add(Review(user_id=uid, card_id=cards[0].id,
                          due=datetime.now(timezone.utc)))
    await db_session.flush()

    body = (await client.get(f"/api/catalog/sections/{sec.id}/items")).json()
    out_cards = {c["card_id"]: c["is_new"] for c in body["items"][0]["cards"]}
    assert out_cards[str(cards[0].id)] is False  # reviewed -> not new
    assert out_cards[str(cards[1].id)] is True   # unseen -> new


@pytest.mark.asyncio
async def test_is_new_is_per_user(client, app, db_session):
    book = await _book(db_session)
    sec = await _section(db_session, book)
    _, cards = await _item(db_session, book, sec, order=1, templates=[("term", 0)])
    await db_session.flush()
    uid_a = await _register(client)  # client's user
    # A Review belonging to ANOTHER user must not flip is_new for this user.
    other = uuid.uuid4()
    from app.models.user import User
    db_session.add(User(id=other, email=f"{other}@example.com",
                        password_hash="x", pace="standard", onboarded=True,
                        points_total=0))
    await db_session.flush()
    db_session.add(Review(user_id=other, card_id=cards[0].id,
                          due=datetime.now(timezone.utc)))
    await db_session.flush()

    body = (await client.get(f"/api/catalog/sections/{sec.id}/items")).json()
    assert body["items"][0]["cards"][0]["is_new"] is True  # other user's review ignored


@pytest.mark.asyncio
async def test_unknown_section_returns_empty(client):
    await _register(client)
    r = await client.get(f"/api/catalog/sections/{uuid.uuid4()}/items")
    assert r.status_code == 200
    assert r.json()["items"] == []


@pytest.mark.asyncio
async def test_requires_auth(client):
    assert (await client.get(f"/api/catalog/sections/{uuid.uuid4()}/items")).status_code == 401

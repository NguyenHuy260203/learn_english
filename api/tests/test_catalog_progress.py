"""Catalog progress: total_cards / done_cards per Section and Book.

Semantics (spec 2026-12-06-study-ux-v2, "Backend — catalog progress",
user requirement #4):
- total_cards = cards NOT suspended for this user (unseen cards count too).
- done_cards  = cards that have a Review row AND are not suspended.
- completed (frontend) = done_cards == total_cards.
Pin: suspending a card (with or without a prior Review) removes it from BOTH
total and done, so the unit completes once every non-suspended card has a
Review.
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest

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


async def _book(db, *, order=0, track="collocation"):
    book = Book(
        id=uuid.uuid4(), slug=f"prog-{uuid.uuid4()}", title=f"B{order}", track=track,
        grouping_label="Unit", importer="x", source_file="x", order=order,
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


async def _acatalog(client):
    r = await client.get("/api/catalog")
    return r.json()["tracks"][0]["books"][0]


@pytest.mark.asyncio
async def test_progress_partial(client, db_session):
    """2 of 3 cards graded -> total=3, done=2, not completed."""
    book = await _book(db_session)
    sec, cards = await _section(db_session, book, 1, 3)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    db_session.add_all(
        [Review(user_id=uid, card_id=c.id, due=now + timedelta(days=1)) for c in cards[:2]]
    )
    await db_session.flush()

    b = await _acatalog(client)
    s = b["sections"][0]
    assert s["id"] == str(sec.id)
    assert (s["total_cards"], s["done_cards"]) == (3, 2)
    assert (b["total_cards"], b["done_cards"]) == (3, 2)
    assert s["done_cards"] != s["total_cards"]


@pytest.mark.asyncio
async def test_progress_completed(client, db_session):
    """All 3 cards graded -> done == total -> completed."""
    book = await _book(db_session)
    sec, cards = await _section(db_session, book, 1, 3)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    db_session.add_all(
        [Review(user_id=uid, card_id=c.id, due=now + timedelta(days=1)) for c in cards]
    )
    await db_session.flush()

    b = await _acatalog(client)
    s = b["sections"][0]
    assert (s["total_cards"], s["done_cards"]) == (3, 3)
    assert s["done_cards"] == s["total_cards"]


@pytest.mark.asyncio
async def test_progress_suspend_with_review(client, db_session):
    """Suspend a card that already has a Review: excluded from total AND done.

    3 cards, all graded -> completed. Then suspend card 3: per spec semantics
    (done = reviewed AND not suspended) both counters drop -> the unit is
    STILL completed. The old buggy semantics reported (total=2, done=3) which
    broke the completed badge forever after any suspend.
    """
    book = await _book(db_session)
    sec, cards = await _section(db_session, book, 1, 3)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    reviews = [
        Review(user_id=uid, card_id=c.id, due=now + timedelta(days=1)) for c in cards
    ]
    db_session.add_all(reviews)
    await db_session.flush()

    # All 3 reviewed -> completed.
    b = await _acatalog(client)
    s = b["sections"][0]
    assert (s["total_cards"], s["done_cards"]) == (3, 3)

    # Suspend card 3 (it HAS a Review): both total and done drop to 2 -> done == total.
    reviews[2].suspended = True
    await db_session.flush()
    b = await _acatalog(client)
    s = b["sections"][0]
    assert (s["total_cards"], s["done_cards"]) == (2, 2)
    assert (b["total_cards"], b["done_cards"]) == (2, 2)
    assert s["done_cards"] == s["total_cards"]


@pytest.mark.asyncio
async def test_progress_suspend_endpoint_on_unreviewed_card(client, app, db_session):
    """The real suspend flow: card with NO Review gets suspended via endpoint.

    Per spec the endpoint creates the Review row (so the card counts as done).
    total_cards excludes it, done_cards includes it → still completed.
    """
    book = await _book(db_session)
    sec, cards = await _section(db_session, book, 1, 3)
    uid = await _register(client)

    b = await _acatalog(client)
    s = b["sections"][0]
    assert (s["total_cards"], s["done_cards"]) == (3, 0)

    r = await client.post("/api/review/suspend", json={"card_id": str(cards[0].id)})
    assert r.status_code == 200

    b = await _acatalog(client)
    s = b["sections"][0]
    assert (s["total_cards"], s["done_cards"]) == (2, 0)
    assert (b["total_cards"], b["done_cards"]) == (2, 0)
    # Not completed yet: the 2 unseen cards still count toward total.
    assert s["done_cards"] != s["total_cards"]


@pytest.mark.asyncio
async def test_progress_suspend_then_grade_rest_completed(client, app, db_session):
    """Reviewer-focus case: suspend 1 card, grade the remaining 2 -> completed.

    Per spec + user requirement #4, a unit is complete when every NON-suspended
    card has a Review. A suspended card must never block completion (old
    semantics: done included suspended Reviews -> done=3 > total=2 -> the
    completed badge could never come back).
    """
    book = await _book(db_session)
    sec, cards = await _section(db_session, book, 1, 3)
    uid = await _register(client)

    # Suspend card 1 first (no Review yet -> endpoint creates a suspended Review).
    r = await client.post("/api/review/suspend", json={"card_id": str(cards[0].id)})
    assert r.status_code == 200
    b = await _acatalog(client)
    s = b["sections"][0]
    assert (s["total_cards"], s["done_cards"]) == (2, 0)

    # Grade the remaining 2 cards.
    now = datetime.now(timezone.utc)
    db_session.add_all(
        [Review(user_id=uid, card_id=c.id, due=now + timedelta(days=1)) for c in cards[1:]]
    )
    await db_session.flush()

    # done == total == 2 -> completed, suspended card does not block it.
    b = await _acatalog(client)
    s = b["sections"][0]
    assert (s["total_cards"], s["done_cards"]) == (2, 2)
    assert (b["total_cards"], b["done_cards"]) == (2, 2)
    assert s["done_cards"] == s["total_cards"]

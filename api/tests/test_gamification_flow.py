"""End-to-end gamification: goals API + award on first grade of a card."""
import uuid

import pytest
from sqlalchemy import select

from app.config import settings
from app.models.book import Book, Section
from app.models.item import Card, Item

PW = "correct-horse-battery"
PTS = settings.POINTS_PER_NEW_CARD
BONUS = settings.GOAL_COMPLETION_BONUS


async def _register(client):
    r = await client.post(
        "/api/auth/register",
        json={"email": f"{uuid.uuid4()}@example.com", "password": PW},
    )
    assert r.status_code == 201


async def _seed(db, n):
    book = Book(
        id=uuid.uuid4(), slug=f"gam-{uuid.uuid4()}", title="B", track="collocation",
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
    return book, cards


async def _grade(client, card):
    r = await client.post("/api/review/grade", json={"card_id": str(card.id), "rating": 3})
    assert r.status_code == 200
    return r.json()


async def _current(client):
    r = await client.get("/api/goals/current")
    assert r.status_code == 200
    return r.json()


def _body(book, target):
    return {"scope_type": "book", "scope_ref": {"book_id": str(book.id)}, "target_new_cards": target}


@pytest.mark.asyncio
async def test_set_goal_and_current_echo(client, db_session):
    book, _ = await _seed(db_session, 1)
    await _register(client)
    r = await client.post("/api/goals", json=_body(book, 2))
    assert r.status_code == 200
    assert r.json()["status"] == "active"
    cur = await _current(client)
    assert cur["goal"]["achieved_new_cards"] == 0
    assert cur["goal"]["target_new_cards"] == 2
    assert cur["reminder"] is False


@pytest.mark.asyncio
async def test_grading_in_scope_completes_goal(client, db_session):
    book, cards = await _seed(db_session, 2)
    await _register(client)
    await client.post("/api/goals", json=_body(book, 2))
    for c in cards:
        await _grade(client, c)
    cur = await _current(client)
    assert cur["goal"]["achieved_new_cards"] == 2
    assert cur["goal"]["status"] == "completed"
    assert cur["points_total"] == 2 * PTS + BONUS
    assert cur["streak"]["current_weeks"] == 1


@pytest.mark.asyncio
async def test_out_of_scope_card_awards_points_only(client, db_session):
    book, _ = await _seed(db_session, 1)
    _, [other] = await _seed(db_session, 1)
    await _register(client)
    await client.post("/api/goals", json=_body(book, 2))
    await _grade(client, other)
    cur = await _current(client)
    assert cur["points_total"] == PTS
    assert cur["goal"]["achieved_new_cards"] == 0


@pytest.mark.asyncio
async def test_regrade_same_card_is_idempotent(client, db_session):
    book, [card, _c2] = await _seed(db_session, 2)
    await _register(client)
    await client.post("/api/goals", json=_body(book, 5))
    await _grade(client, card)
    before = await _current(client)
    await _grade(client, card)
    after = await _current(client)
    assert before["points_total"] == after["points_total"] == PTS
    assert before["goal"]["achieved_new_cards"] == after["goal"]["achieved_new_cards"] == 1


@pytest.mark.asyncio
async def test_current_requires_auth(client):
    assert (await client.get("/api/goals/current")).status_code == 401
    body = {"scope_type": "book", "scope_ref": {"book_id": str(uuid.uuid4())},
            "target_new_cards": 5}
    assert (await client.post("/api/goals", json=body)).status_code == 401


@pytest.mark.asyncio
async def test_edit_keeps_achieved_and_completed_locks(client, db_session):
    book, cards = await _seed(db_session, 2)
    await _register(client)
    await client.post("/api/goals", json=_body(book, 3))
    await _grade(client, cards[0])
    r = await client.post("/api/goals", json=_body(book, 2))
    assert r.status_code == 200
    assert r.json()["achieved_new_cards"] == 1
    assert r.json()["target_new_cards"] == 2
    await _grade(client, cards[1])
    assert (await _current(client))["goal"]["status"] == "completed"
    r = await client.post("/api/goals", json=_body(book, 4))
    assert r.status_code == 409

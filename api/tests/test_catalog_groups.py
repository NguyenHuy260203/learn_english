"""GET /api/catalog: per-group progress breakdown on Section/Book nodes.

group_of(template) maps card templates to study groups ("collocation" /
"sentence"); templates outside any group contribute to no group. Suspended
cards are excluded from all group counters, same as the total counters.
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fsrs import State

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


async def _seed_book_templates(db, n_items, templates):
    """Book with n_items, each item getting one card per template in the list."""
    book = Book(
        id=uuid.uuid4(), slug=f"bg-{uuid.uuid4()}", title="B", track="collocation",
        grouping_label="Unit", importer="x", source_file="x", order=999,
    )
    sec = Section(id=uuid.uuid4(), book_id=book.id, order=1, label="Unit 1", title="U")
    db.add_all([book, sec])
    await db.flush()
    cards = []
    for i in range(n_items):
        item = Item(
            id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=i,
            kind="word", term=f"{book.slug}-t{i}", payload={"definition_vi": f"d{i}"},
        )
        db.add(item)
        await db.flush()
        for j, tpl in enumerate(templates):
            card = Card(id=uuid.uuid4(), item_id=item.id, template=tpl, order=j)
            db.add(card)
            cards.append(card)
    await db.flush()
    return book, sec, cards


@pytest.mark.asyncio
async def test_catalog_groups_breakdown(client, db_session):
    # 2 items x ["term_def", "sent_en_vi"] -> 2 collocation + 2 sentence cards.
    book, _, cards = await _seed_book_templates(
        db_session, 2, ["term_def", "sent_en_vi"]
    )
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    # Grade one term_def card (due in the past -> done + due).
    db_session.add(Review(
        user_id=uid, card_id=cards[0].id, due=now - timedelta(hours=1),
        state=State.Review.value, stability=1, difficulty=5, reps=1, lapses=0,
    ))
    # Suspend one sent_en_vi card (excluded from every counter).
    db_session.add(Review(
        user_id=uid, card_id=cards[1].id, due=now, suspended=True,
        state=State.Review.value, stability=1, difficulty=5, reps=1, lapses=0,
    ))
    await db_session.flush()

    b = (await client.get("/api/catalog")).json()["tracks"][0]["books"][0]
    sec = b["sections"][0]
    assert sec["groups"] == {
        "collocation": {
            "total_cards": 2, "done_cards": 1, "due_count": 1, "new_count": 1,
        },
        "sentence": {
            "total_cards": 1, "done_cards": 0, "due_count": 0, "new_count": 1,
        },
    }
    # Book-level groups = sum of its sections.
    assert b["groups"] == sec["groups"]


@pytest.mark.asyncio
async def test_catalog_groups_unknown_template_only(client, db_session):
    # A book whose cards use a template outside any group -> empty groups.
    await _seed_book_templates(db_session, 2, ["term"])
    await _register(client)
    b = (await client.get("/api/catalog")).json()["tracks"][0]["books"][0]
    assert b["groups"] == {}
    assert b["sections"][0]["groups"] == {}
    # Totals are untouched by group mapping.
    assert b["total_cards"] == 2
    assert b["sections"][0]["total_cards"] == 2


async def _seed_book_two_sections(db):
    """Book with 2 sections; each has 1 item x [term_def, sent_en_vi]."""
    book = Book(
        id=uuid.uuid4(), slug=f"bg2-{uuid.uuid4()}", title="B2",
        track="collocation", grouping_label="Unit", importer="x",
        source_file="x", order=998,
    )
    db.add(book)
    await db.flush()
    secs, cards = [], []
    for s in range(2):
        sec = Section(
            id=uuid.uuid4(), book_id=book.id, order=s + 1,
            label=f"Unit {s + 1}", title=f"U{s + 1}",
        )
        db.add(sec)
        await db.flush()
        item = Item(
            id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=0,
            kind="word", term=f"{book.slug}-s{s}", payload={"definition_vi": "d"},
        )
        db.add(item)
        await db.flush()
        for j, tpl in enumerate(["term_def", "sent_en_vi"]):
            card = Card(id=uuid.uuid4(), item_id=item.id, template=tpl, order=j)
            db.add(card)
            cards.append((s, card))
    await db.flush()
    return book, secs, cards


@pytest.mark.asyncio
async def test_catalog_book_groups_sum_across_sections(client, db_session):
    # Two sections of one book share groups; each section has different
    # progress, so BookNode.groups must be the per-group SUM of both
    # sections (this exercises the accumulation branch, not model_copy()).
    book, _, cards = await _seed_book_two_sections(db_session)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    # Section 1: grade its term_def card, due in the past.
    db_session.add(Review(
        user_id=uid, card_id=cards[0][1].id, due=now - timedelta(hours=1),
        state=State.Review.value, stability=1, difficulty=5, reps=1, lapses=0,
    ))
    # Section 2: grade its term_def card but due in the FUTURE (done, not due).
    # cards order: (s1 term_def, s1 sent_en_vi, s2 term_def, s2 sent_en_vi).
    db_session.add(Review(
        user_id=uid, card_id=cards[2][1].id, due=now + timedelta(days=3),
        state=State.Review.value, stability=1, difficulty=5, reps=1, lapses=0,
    ))
    await db_session.flush()

    b = (await client.get("/api/catalog")).json()["tracks"][0]["books"][0]
    assert [s["label"] for s in b["sections"]] == ["Unit 1", "Unit 2"]
    s1, s2 = b["sections"]
    # Section 1: collocation done+due; sentence new.
    assert s1["groups"] == {
        "collocation": {
            "total_cards": 1, "done_cards": 1, "due_count": 1, "new_count": 0,
        },
        "sentence": {
            "total_cards": 1, "done_cards": 0, "due_count": 0, "new_count": 1,
        },
    }
    # Section 2: collocation done but NOT due; sentence new.
    assert s2["groups"] == {
        "collocation": {
            "total_cards": 1, "done_cards": 1, "due_count": 0, "new_count": 0,
        },
        "sentence": {
            "total_cards": 1, "done_cards": 0, "due_count": 0, "new_count": 1,
        },
    }
    # Book groups == exact per-group sum of the two sections.
    assert b["groups"] == {
        "collocation": {
            "total_cards": 2, "done_cards": 2, "due_count": 1, "new_count": 0,
        },
        "sentence": {
            "total_cards": 2, "done_cards": 0, "due_count": 0, "new_count": 2,
        },
    }

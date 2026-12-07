import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models.book import Book, Section
from app.models.item import Card, Item
from app.models.review import Review, ReviewLog

PW = "correct-horse-battery"


async def _register(client):
    r = await client.post(
        "/api/auth/register",
        json={"email": f"{uuid.uuid4()}@example.com", "password": PW},
    )
    assert r.status_code == 201
    return uuid.UUID(r.json()["id"])


async def _seed_book(db, order, n_items, track="collocation"):
    book = Book(
        id=uuid.uuid4(), slug=f"b-{uuid.uuid4()}", title="B", track=track,
        grouping_label="Unit", importer="x", source_file="x", order=order,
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
        card = Card(id=uuid.uuid4(), item_id=item.id, template="term", order=0)
        db.add(card)
        cards.append(card)
    await db.flush()
    return book, sec, cards


async def _seed_book_templates(db, n_items, templates):
    """Book with n_items, each item getting one card per template in the list."""
    book = Book(
        id=uuid.uuid4(), slug=f"b-{uuid.uuid4()}", title="B", track="collocation",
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
async def test_queue_requires_auth(client):
    r = await client.get("/api/review/queue")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_queue_new_user_gets_pace_new_cards(client, db_session):
    book, _, cards = await _seed_book(db_session, 1, 12)
    await _register(client)
    r = await client.get("/api/review/queue")
    assert r.status_code == 200
    body = r.json()
    assert body["new_remaining"] == 10  # budget is display-only now
    assert body["due_count"] == 0
    # pace no longer caps the queue: all available new cards are served
    new = [c for c in body["cards"] if c["is_new"]]
    assert len(new) == 12
    assert body["cards"][0]["card_id"] == str(cards[0].id)
    assert body["cards"][0]["due"] is None
    assert body["cards"][0]["track"] == "collocation"
    assert body["cards"][0]["payload"] == {"definition_vi": "d0"}


@pytest.mark.asyncio
async def test_queue_scope_by_book(client, db_session):
    a, _, _ = await _seed_book(db_session, 1, 3)
    b, _, _ = await _seed_book(db_session, 2, 3, track="sentence")
    await _register(client)
    r = await client.get(f"/api/review/queue?book={b.slug}")
    assert r.status_code == 200
    cards = r.json()["cards"]
    assert len(cards) == 3
    assert all(c["term"].startswith(b.slug) for c in cards)
    assert all(c["track"] == "sentence" for c in cards)


@pytest.mark.asyncio
async def test_queue_scope_by_section_and_limit(client, db_session):
    _, sec, _ = await _seed_book(db_session, 1, 4)
    await _seed_book(db_session, 2, 4)
    await _register(client)
    r = await client.get(f"/api/review/queue?section={sec.id}&limit=2")
    cards = r.json()["cards"]
    assert len(cards) == 2


@pytest.mark.asyncio
async def test_queue_due_after_seeded_review(client, db_session):
    _, _, cards = await _seed_book(db_session, 1, 3)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    db_session.add(Review(
        user_id=uid, card_id=cards[2].id, due=now - timedelta(hours=1),
        stability=1.0, difficulty=5.0, reps=1, lapses=0, state=2,
        last_reviewed=now - timedelta(days=1),
    ))
    await db_session.flush()
    r = await client.get("/api/review/queue")
    body = r.json()
    assert body["due_count"] == 1
    first = body["cards"][0]
    assert first["card_id"] == str(cards[2].id)
    assert first["is_new"] is False
    assert first["due"] is not None
    # the reviewed card is not also served as new
    new_ids = [c["card_id"] for c in body["cards"] if c["is_new"]]
    assert str(cards[2].id) not in new_ids
    assert len(new_ids) == 2


@pytest.mark.asyncio
async def test_queue_serves_new_even_when_budget_spent(client, db_session):
    _, _, cards = await _seed_book(db_session, 1, 15)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    # 8 cards introduced today -> budget remaining 2, but pace no longer caps:
    # they have no Review row, so all 15 still come back as new cards.
    for c in cards[:8]:
        db_session.add(ReviewLog(
            id=uuid.uuid4(), user_id=uid, card_id=c.id, rating=3, reviewed_at=now
        ))
    await db_session.flush()
    r = await client.get("/api/review/queue")
    body = r.json()
    assert body["new_remaining"] == 2  # budget still reported for display
    assert len([c for c in body["cards"] if c["is_new"]]) == 15


@pytest.mark.asyncio
async def test_queue_user_isolation(client, db_session):
    from app.models.user import User

    _, _, cards = await _seed_book(db_session, 1, 1)
    x = cards[0]
    await _register(client)  # user A
    other = User(
        id=uuid.uuid4(), email=f"{uuid.uuid4()}@x.io", password_hash="x", pace="standard"
    )
    db_session.add(other)
    await db_session.flush()
    now = datetime.now(timezone.utc)
    db_session.add(Review(
        user_id=other.id, card_id=x.id, due=now - timedelta(hours=1),
        stability=1.0, difficulty=5.0, reps=1, lapses=0, state=2,
        last_reviewed=now - timedelta(days=1),
    ))
    await db_session.flush()
    body = (await client.get("/api/review/queue")).json()
    assert body["due_count"] == 0
    assert [(c["card_id"], c["is_new"]) for c in body["cards"]] == [(str(x.id), True)]


@pytest.mark.asyncio
async def test_queue_budget_zero_still_serves_new(client, db_session):
    """Pace is a daily target, not a cap: exhausted budget (0) no longer blocks."""
    _, _, cards = await _seed_book(db_session, 1, 12)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    for c in cards[:10]:
        db_session.add(ReviewLog(
            id=uuid.uuid4(), user_id=uid, card_id=c.id, rating=3, reviewed_at=now
        ))
    await db_session.flush()
    body = (await client.get("/api/review/queue")).json()
    assert body["new_remaining"] == 0
    new = [c for c in body["cards"] if c["is_new"]]
    assert len(new) == 12
    assert {c["card_id"] for c in new} == {str(c.id) for c in cards}


@pytest.mark.asyncio
async def test_queue_limit_truncates_due(client, db_session):
    _, _, cards = await _seed_book(db_session, 1, 6)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    for i, c in enumerate(cards[:4]):
        db_session.add(Review(
            user_id=uid, card_id=c.id, due=now - timedelta(hours=10 - i),
            stability=1.0, difficulty=5.0, reps=1, lapses=0, state=2,
            last_reviewed=now - timedelta(days=1),
        ))
    await db_session.flush()
    body = (await client.get("/api/review/queue?limit=2")).json()
    assert body["due_count"] == 4
    assert len(body["cards"]) == 2
    assert all(not c["is_new"] for c in body["cards"])
    assert [c["card_id"] for c in body["cards"]] == [str(cards[0].id), str(cards[1].id)]


@pytest.mark.asyncio
async def test_queue_negative_limit_is_422(client):
    await _register(client)
    r = await client.get("/api/review/queue?limit=-1")
    assert r.status_code == 422


async def _seed_due(db, uid, cards, n):
    now = datetime.now(timezone.utc)
    for i, c in enumerate(cards[:n]):
        db.add(Review(
            user_id=uid, card_id=c.id, due=now - timedelta(hours=10 - i),
            stability=1.0, difficulty=5.0, reps=1, lapses=0, state=2,
            last_reviewed=now - timedelta(days=1),
        ))
    await db.flush()


@pytest.mark.asyncio
async def test_queue_due_capped_by_default(client, db_session, monkeypatch):
    monkeypatch.setattr("app.review.queue.DEFAULT_DUE_CAP", 2)
    _, _, cards = await _seed_book(db_session, 1, 3)
    uid = await _register(client)
    await _seed_due(db_session, uid, cards, 3)
    body = (await client.get("/api/review/queue")).json()
    assert len(body["cards"]) == 2
    assert all(not c["is_new"] for c in body["cards"])
    assert body["due_count"] == 3  # true backlog size, not capped


@pytest.mark.asyncio
async def test_queue_new_skipped_when_due_fills_limit(client, db_session):
    _, _, cards = await _seed_book(db_session, 1, 8)
    uid = await _register(client)
    await _seed_due(db_session, uid, cards, 3)
    body = (await client.get("/api/review/queue?limit=2")).json()
    assert len(body["cards"]) == 2
    assert all(not c["is_new"] for c in body["cards"])
    assert body["due_count"] == 3


@pytest.mark.asyncio
async def test_queue_group_filter(client, db_session):
    book, _, _ = await _seed_book_templates(db_session, 2, ["term_def", "sent_en_vi"])
    await _register(client)
    r = await client.get(f"/api/review/queue?book={book.slug}&group=sentence")
    assert r.status_code == 200
    cards = r.json()["cards"]
    assert len(cards) == 2
    assert all(c["template"] == "sent_en_vi" for c in cards)


@pytest.mark.asyncio
async def test_queue_no_group_returns_all_templates(client, db_session):
    book, _, _ = await _seed_book_templates(
        db_session, 1, ["term_def", "cloze", "sent_en_vi"]
    )
    await _register(client)
    r = await client.get(f"/api/review/queue?book={book.slug}")
    assert len(r.json()["cards"]) == 3


@pytest.mark.asyncio
async def test_queue_group_invalid_returns_422(client, db_session):
    await _seed_book_templates(db_session, 1, ["term_def"])
    await _register(client)
    r = await client.get("/api/review/queue?group=bogus")
    assert r.status_code == 422


async def _seed_due_on(db, uid, card):
    now = datetime.now(timezone.utc)
    db.add(Review(
        user_id=uid, card_id=card.id, due=now - timedelta(hours=1),
        stability=1.0, difficulty=5.0, reps=1, lapses=0, state=2,
        last_reviewed=now - timedelta(days=1),
    ))
    await db.flush()


@pytest.mark.asyncio
async def test_queue_no_group_multi_group_item_due_serves_every_group(
    client, db_session
):
    """No group filter: a multi-group item with both cards due serves both.

    due_pick must mirror new_pick's group-aware semantics (owner-approved:
    no-group returns all templates). A term_def + sent_en_vi item with both
    cards due yields TWO cards (one per group), matching due_count.
    """
    book, _, cards = await _seed_book_templates(
        db_session, 1, ["term_def", "sent_en_vi"]
    )
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    for c in cards:  # both the term_def AND the sent_en_vi card are due
        db_session.add(Review(
            user_id=uid, card_id=c.id, due=now - timedelta(hours=1),
            stability=1.0, difficulty=5.0, reps=1, lapses=0, state=2,
            last_reviewed=now - timedelta(days=1),
        ))
    await db_session.flush()
    r = await client.get(f"/api/review/queue?book={book.slug}")
    assert r.status_code == 200
    body = r.json()
    assert body["due_count"] == 2
    served = [c["card_id"] for c in body["cards"]]
    assert sorted(served) == sorted(str(c.id) for c in cards)
    assert all(not c["is_new"] for c in body["cards"])


@pytest.mark.asyncio
async def test_queue_group_sentence_not_blocked_by_due_collocation_sibling(
    client, db_session
):
    """?group=sentence: a due term_def sibling must NOT suppress the new sent_en_vi card.

    The two study parts are independent (separate progress): a sentence session
    must still receive sentence cards even when the item's collocation card is due.
    """
    book, _, cards = await _seed_book_templates(db_session, 1, ["term_def", "sent_en_vi"])
    uid = await _register(client)
    term_def = next(c for c in cards if c.template == "term_def")
    sent = next(c for c in cards if c.template == "sent_en_vi")
    await _seed_due_on(db_session, uid, term_def)
    r = await client.get(f"/api/review/queue?book={book.slug}&group=sentence")
    assert r.status_code == 200
    body = r.json()
    assert [c["card_id"] for c in body["cards"]] == [str(sent.id)]
    assert body["cards"][0]["is_new"] is True
    assert body["cards"][0]["template"] == "sent_en_vi"


@pytest.mark.asyncio
async def test_queue_group_collocation_not_blocked_by_due_sentence_sibling(
    client, db_session
):
    """Symmetric path: ?group=collocation still serves term_def despite a due sent_en_vi sibling."""
    book, _, cards = await _seed_book_templates(db_session, 1, ["term_def", "sent_en_vi"])
    uid = await _register(client)
    term_def = next(c for c in cards if c.template == "term_def")
    sent = next(c for c in cards if c.template == "sent_en_vi")
    await _seed_due_on(db_session, uid, sent)
    r = await client.get(f"/api/review/queue?book={book.slug}&group=collocation")
    assert r.status_code == 200
    body = r.json()
    assert [c["card_id"] for c in body["cards"]] == [str(term_def.id)]
    assert body["cards"][0]["is_new"] is True
    assert body["cards"][0]["template"] == "term_def"


@pytest.mark.asyncio
async def test_queue_no_group_due_sibling_still_suppresses_same_group_sibling(
    client, db_session
):
    """No group filter: sibling suppression keeps per-group behavior.

    Owner-approved Task 3 semantics: without a group filter a multi-group item
    serves ALL its templates (test_queue_no_group_returns_all_templates). What
    must not change is the *same-group* sibling rule: with two sentence
    siblings, a due one still suppresses the other's new card.
    """
    book, _, cards = await _seed_book_templates(
        db_session, 1, ["sent_en_vi", "en_vi"]
    )
    uid = await _register(client)
    first, second = cards  # order 0 and order 1, both in the sentence group
    await _seed_due_on(db_session, uid, second)
    r = await client.get(f"/api/review/queue?book={book.slug}")
    assert r.status_code == 200
    body = r.json()
    # the due sentence card is served; its same-group new sibling is suppressed
    assert [c["card_id"] for c in body["cards"]] == [str(second.id)]
    assert body["cards"][0]["is_new"] is False
    assert str(first.id) not in [c["card_id"] for c in body["cards"]]

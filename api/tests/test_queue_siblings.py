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


async def _seed_items(db, n_items):
    """Sentence book; each item gets two sibling cards (en_vi order 0, vi_en order 1)."""
    book = Book(
        id=uuid.uuid4(), slug=f"b-{uuid.uuid4()}", title="B", track="sentence",
        grouping_label="Part", importer="x", source_file="x", order=1,
    )
    sec = Section(id=uuid.uuid4(), book_id=book.id, order=1, label="Part 1", title="P")
    db.add_all([book, sec])
    await db.flush()
    pairs = []
    for i in range(n_items):
        item = Item(
            id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=i,
            kind="sentence", term=f"t{i}", payload={},
        )
        db.add(item)
        await db.flush()
        a = Card(id=uuid.uuid4(), item_id=item.id, template="en_vi", order=0)
        b = Card(id=uuid.uuid4(), item_id=item.id, template="vi_en", order=1)
        db.add_all([a, b])
        pairs.append((item, a, b))
    await db.flush()
    return book, pairs


def _due(uid, card, hours_ago):
    now = datetime.now(timezone.utc)
    return Review(
        user_id=uid, card_id=card.id, due=now - timedelta(hours=hours_ago),
        stability=1.0, difficulty=5.0, reps=1, lapses=0, state=2,
        last_reviewed=now - timedelta(days=1),
    )


async def _queue(client, book):
    return (await client.get(f"/api/review/queue?book={book.slug}")).json()


@pytest.mark.asyncio
async def test_both_new_siblings_not_in_same_queue(client, db_session):
    book, [(item, a, b)] = await _seed_items(db_session, 1)
    await _register(client)
    body = await _queue(client, book)
    assert [c["card_id"] for c in body["cards"]] == [str(a.id)]  # lower Card.order
    assert body["cards"][0]["item_id"] == str(item.id)


@pytest.mark.asyncio
async def test_prefers_due_sibling_over_new(client, db_session):
    book, [(item, a, b)] = await _seed_items(db_session, 1)
    uid = await _register(client)
    db_session.add(_due(uid, b, 1))  # the HIGHER-order sibling is due
    await db_session.flush()
    body = await _queue(client, book)
    assert len(body["cards"]) == 1
    assert body["cards"][0]["card_id"] == str(b.id)
    assert body["cards"][0]["is_new"] is False


@pytest.mark.asyncio
async def test_two_due_siblings_only_one_returned(client, db_session):
    book, [(item, a, b)] = await _seed_items(db_session, 1)
    uid = await _register(client)
    db_session.add_all([_due(uid, a, 1), _due(uid, b, 5)])  # b due earlier
    await db_session.flush()
    body = await _queue(client, book)
    assert [c["card_id"] for c in body["cards"]] == [str(b.id)]


@pytest.mark.asyncio
async def test_distinct_items_both_appear(client, db_session):
    book, pairs = await _seed_items(db_session, 2)
    await _register(client)
    body = await _queue(client, book)
    assert [c["item_id"] for c in body["cards"]] == [str(p[0].id) for p in pairs]


@pytest.mark.asyncio
async def test_due_count_still_counts_all_due_cards(client, db_session):
    book, [(item, a, b)] = await _seed_items(db_session, 1)
    uid = await _register(client)
    db_session.add_all([_due(uid, a, 1), _due(uid, b, 2)])
    await db_session.flush()
    body = await _queue(client, book)
    assert body["due_count"] == 2
    assert len(body["cards"]) == 1


@pytest.mark.asyncio
async def test_group_sentence_due_same_group_sibling_still_blocks_new_sibling(
    client, db_session
):
    """?group=sentence: a due vi_en sibling still blocks the new en_vi card.

    Group-scoped sibling suppression: the due sibling belongs to the same group
    here (both are sentence templates), so the old per-item rule still applies
    within a group — the new en_vi sibling is suppressed while the due card is
    served. Cross-group due siblings do NOT block (see the symmetric tests).
    """
    book, [(item, a, b)] = await _seed_items(db_session, 1)
    uid = await _register(client)
    db_session.add(_due(uid, b, 1))  # vi_en is due
    await db_session.flush()
    r = await client.get(f"/api/review/queue?book={book.slug}&group=sentence")
    body = r.json()
    # the due vi_en card IS in the sentence group, so due_pick serves it and the
    # new en_vi sibling remains suppressed (sibling rule scoped to the group)
    assert [c["card_id"] for c in body["cards"]] == [str(b.id)]
    assert body["cards"][0]["is_new"] is False

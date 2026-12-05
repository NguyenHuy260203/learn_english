import uuid

import pytest

from app.gamification.scope import card_in_scope
from app.models import Book, Card, Item, Section


async def _seed(db, slug):
    book = Book(id=uuid.uuid4(), slug=slug, title=slug, track="collocation",
                importer="x", source_file="x.json", order=0)
    s1 = Section(id=uuid.uuid4(), book_id=book.id, order=1, label="Unit 1", title="One")
    s2 = Section(id=uuid.uuid4(), book_id=book.id, order=2, label="Unit 2", title="Two")
    db.add_all([book, s1, s2])
    await db.flush()
    cards = []
    for i, sec in enumerate((s1, s2)):
        item = Item(id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=i,
                    kind="word", term=f"t{i}", payload={})
        db.add(item)
        await db.flush()
        card = Card(id=uuid.uuid4(), item_id=item.id, template="front", order=0)
        db.add(card)
        cards.append(card)
    await db.flush()
    return book, (s1, s2), cards


async def test_book_scope(db_session):
    book, _, (c1, _c2) = await _seed(db_session, "b1")
    other, _, _ = await _seed(db_session, "b2")
    assert await card_in_scope(db_session, c1.id, "book", {"book_id": str(book.id)})
    assert not await card_in_scope(db_session, c1.id, "book", {"book_id": str(other.id)})


async def test_section_scope(db_session):
    _, (s1, s2), (c1, _c2) = await _seed(db_session, "b1")
    assert await card_in_scope(db_session, c1.id, "section", {"section_id": str(s1.id)})
    assert not await card_in_scope(db_session, c1.id, "section", {"section_id": str(s2.id)})


async def test_cardset_scope(db_session):
    _, _, (c1, c2) = await _seed(db_session, "b1")
    ref = {"card_ids": [str(c1.id)]}
    assert await card_in_scope(db_session, c1.id, "cardset", ref)
    assert not await card_in_scope(db_session, c2.id, "cardset", ref)


async def test_unknown_scope_type(db_session):
    with pytest.raises(ValueError):
        await card_in_scope(db_session, uuid.uuid4(), "galaxy", {})


async def test_missing_card_false(db_session):
    book, (s1, _), _ = await _seed(db_session, "b1")
    ghost = uuid.uuid4()
    assert not await card_in_scope(db_session, ghost, "book", {"book_id": str(book.id)})
    assert not await card_in_scope(db_session, ghost, "section", {"section_id": str(s1.id)})

import pytest
import sqlalchemy as sa

from app.ids import book_id, card_id, item_id, section_id
from app.importers.base import (
    ImportStats, ParsedBook, ParsedCard, ParsedItem, ParsedSection, load,
)
from app.models import Book, Card, Item, Section

SLUG = "tiny-book"


def _cards():
    return [ParsedCard("front", 0), ParsedCard("cloze", 1)]


def make_book(term="alpha", payload=None) -> ParsedBook:
    payload = payload if payload is not None else {"x": 1}
    return ParsedBook(
        slug=SLUG, title="Tiny", track="collocation", grouping_label="Unit",
        importer="tiny", source_file="tiny.json", order=0,
        sections=[
            ParsedSection(1, "Unit 1", "One", [
                ParsedItem(0, "word", term, payload, _cards()),
                ParsedItem(1, "word", "beta", {}, _cards()),
            ]),
            ParsedSection(2, "Unit 2", "Two", [
                ParsedItem(0, "word", "gamma", {}, _cards()),
            ]),
        ],
    )


async def _count(session, model):
    return (await session.execute(sa.select(sa.func.count()).select_from(model))).scalar_one()


async def test_load_inserts_counts(db_session):
    stats = await load(db_session, make_book())
    assert stats == ImportStats(sections=2, items=3, cards=6)
    assert (await db_session.get(Book, book_id(SLUG))).slug == SLUG
    assert await db_session.get(Section, section_id(SLUG, 2)) is not None
    iid = item_id(SLUG, 1, 1)
    assert (await db_session.get(Item, iid)).term == "beta"
    assert await db_session.get(Card, card_id(iid, "cloze")) is not None


async def test_load_is_idempotent(db_session):
    await load(db_session, make_book())
    await load(db_session, make_book())
    assert await _count(db_session, Book) == 1
    assert await _count(db_session, Section) == 2
    assert await _count(db_session, Item) == 3
    assert await _count(db_session, Card) == 6


async def test_load_upsert_updates_mutable_fields(db_session):
    await load(db_session, make_book())
    iid = item_id(SLUG, 1, 0)
    await load(db_session, make_book(term="ALPHA2", payload={"x": 2}))
    row = (await db_session.execute(
        sa.select(Item.id, Item.term, Item.payload).where(Item.id == iid)
    )).one()
    assert row.term == "ALPHA2" and row.payload == {"x": 2}
    assert await _count(db_session, Item) == 3


async def test_load_never_deletes_absent_rows(db_session):
    await load(db_session, make_book())
    smaller = make_book()
    smaller.sections[0].items.pop()
    await load(db_session, smaller)
    assert await _count(db_session, Item) == 3
    assert await _count(db_session, Card) == 6


async def test_load_rejects_pipe_in_slug(db_session):
    bad = make_book()
    bad.slug = "a|b"
    with pytest.raises(ValueError):
        await load(db_session, bad)

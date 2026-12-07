"""Re-import must keep ids stable and never lose learner Review history."""
import copy
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.ids import card_id as make_card_id, item_id
from app.importers.base import ParsedBook, load
from app.importers.collocation_merged import CollocationMergedImporter
from app.models import Card, Item, Review, User

SRC = str(Path(__file__).resolve().parents[2] / "pdf_vocabulary" / "all_vocabulary_merged.json")


@pytest.fixture(scope="module")
def parsed() -> ParsedBook:
    full = CollocationMergedImporter().parse(SRC)
    return ParsedBook(**{**full.__dict__, "sections": full.sections[:2]})


async def _ids(session, model):
    return set((await session.scalars(select(model.id))).all())


async def _count(session, model):
    return await session.scalar(select(func.count()).select_from(model))


async def _seed_review(session, card_id):
    user = User(id=uuid.uuid4(), email=f"{uuid.uuid4()}@t.test", password_hash="x", pace="standard")
    session.add(user)
    await session.flush()
    session.add(Review(
        user_id=user.id, card_id=card_id, due=datetime(2030, 1, 1, tzinfo=timezone.utc),
        stability=3.5, difficulty=4.2, reps=7, lapses=1, state=2,
    ))
    await session.flush()
    return user.id


async def test_reimport_stable_ids(db_session, parsed):
    await load(db_session, parsed)
    items, cards = await _ids(db_session, Item), await _ids(db_session, Card)
    n_items, n_cards = await _count(db_session, Item), await _count(db_session, Card)
    assert n_items > 0 and n_cards > 0
    await load(db_session, parsed)
    assert await _ids(db_session, Item) == items
    assert await _ids(db_session, Card) == cards
    assert await _count(db_session, Item) == n_items
    assert await _count(db_session, Card) == n_cards


async def test_vocab_merged_has_sent_en_vi_card_and_example_vi(db_session, parsed):
    await load(db_session, parsed)
    target = parsed.sections[0].items[0]
    iid = item_id(parsed.slug, parsed.sections[0].order, target.index)
    stored = set((await db_session.scalars(
        select(Card.template).where(Card.item_id == iid))).all())
    assert stored == {"term_def", "cloze", "sent_en_vi"}
    row = await db_session.get(Item, iid)
    assert row.payload["example_vi"]
    await load(db_session, parsed)
    db_session.expire_all()
    row = await db_session.get(Item, iid)
    assert row.payload["example_vi"]
    stored = set((await db_session.scalars(
        select(Card.template).where(Card.item_id == iid))).all())
    assert stored == {"term_def", "cloze", "sent_en_vi"}


async def test_reimport_preserves_review(db_session, parsed):
    await load(db_session, parsed)
    cid = (await db_session.scalars(select(Card.id).limit(1))).one()
    uid = await _seed_review(db_session, cid)
    await load(db_session, parsed)
    rev = (await db_session.scalars(select(Review).where(Review.user_id == uid))).one()
    assert rev.card_id == cid
    assert (rev.reps, rev.lapses, rev.state, rev.stability) == (7, 1, 2, 3.5)


async def test_text_correction_keeps_id(db_session, parsed):
    await load(db_session, parsed)
    target = parsed.sections[0].items[0]
    iid = item_id(parsed.slug, parsed.sections[0].order, target.index)
    cid = (await db_session.scalars(select(Card.id).where(Card.item_id == iid).limit(1))).one()
    uid = await _seed_review(db_session, cid)
    n_items, n_cards = await _count(db_session, Item), await _count(db_session, Card)
    expected_cids = {make_card_id(iid, c.template) for c in target.cards}
    assert cid in expected_cids

    edited = copy.deepcopy(parsed)
    edited.sections[0].items[0].term = target.term + " (corrected)"
    edited.sections[0].items[0].payload["note"] = "fixed"
    await load(db_session, edited)

    row = await db_session.get(Item, iid)
    await db_session.refresh(row)
    assert row.term == target.term + " (corrected)"
    assert row.payload["note"] == "fixed"
    assert await _count(db_session, Item) == n_items
    assert await _count(db_session, Card) == n_cards
    stored = set((await db_session.scalars(select(Card.id).where(Card.item_id == iid))).all())
    assert stored == expected_cids
    db_session.expire_all()
    (await db_session.execute(
        select(Review).where(Review.user_id == uid, Review.card_id == cid))).scalars().one()


async def test_card_ids_stable_and_order_updates(db_session, parsed):
    await load(db_session, parsed)
    before = {c.id: (c.template, c.order) for c in (await db_session.scalars(select(Card))).all()}
    edited = copy.deepcopy(parsed)
    pc = edited.sections[0].items[0].cards[0]
    pc.order = pc.order + 50
    await load(db_session, edited)
    db_session.expire_all()
    after = {c.id: (c.template, c.order) for c in (await db_session.scalars(select(Card))).all()}
    assert set(after) == set(before)
    changed = {k for k in before if before[k] != after[k]}
    assert len(changed) == 1
    k = changed.pop()
    assert after[k] == (before[k][0], pc.order)

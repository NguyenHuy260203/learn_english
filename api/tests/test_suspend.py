import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.models.book import Book, Section
from app.models.item import Card, Item
from app.models.review import Review, ReviewLog
from app.review.fsrs import SCHEDULER, apply, new_fsrs_card, review_fields_from_card

PW = "correct-horse-battery"


async def _register(client):
    r = await client.post(
        "/api/auth/register",
        json={"email": f"{uuid.uuid4()}@example.com", "password": PW},
    )
    assert r.status_code == 201
    return uuid.UUID(r.json()["id"])


async def _seed_card(db, *, term="t0", template="term"):
    book = Book(
        id=uuid.uuid4(), slug=f"b-{uuid.uuid4()}", title="Test Book", track="collocation",
        grouping_label="Unit", importer="x", source_file="x", order=1,
    )
    sec = Section(id=uuid.uuid4(), book_id=book.id, order=1, label="Unit 1", title="U")
    db.add_all([book, sec])
    await db.flush()
    item = Item(
        id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=0,
        kind="word", term=term, payload={"definition_vi": "d"},
    )
    db.add(item)
    await db.flush()
    card = Card(id=uuid.uuid4(), item_id=item.id, template=template, order=0)
    db.add(card)
    await db.flush()
    return card


# ---------------------------------------------------------------------------
# Queue exclusion
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_suspend_removes_card_from_due_and_new_queue(client, db_session):
    card = await _seed_card(db_session)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    # Make the card due.
    db_session.add(Review(
        user_id=uid, card_id=card.id, due=now - timedelta(hours=1),
        stability=1.0, difficulty=5.0, reps=1, lapses=0, state=1,
        last_reviewed=now - timedelta(days=1),
    ))
    await db_session.flush()
    r = await client.get("/api/review/queue")
    assert r.status_code == 200
    assert r.json()["due_count"] == 1

    r = await client.post("/api/review/suspend", json={"card_id": str(card.id)})
    assert r.status_code == 200

    r = await client.get("/api/review/queue")
    body = r.json()
    ids = [c["card_id"] for c in body["cards"]]
    assert str(card.id) not in ids
    assert body["due_count"] == 0


@pytest.mark.asyncio
async def test_unsuspend_restores_card_to_due(client, db_session):
    card = await _seed_card(db_session)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    db_session.add(Review(
        user_id=uid, card_id=card.id, due=now - timedelta(hours=1),
        stability=1.0, difficulty=5.0, reps=1, lapses=0, state=1,
        last_reviewed=now - timedelta(days=1),
    ))
    await db_session.flush()
    await client.post("/api/review/suspend", json={"card_id": str(card.id)})
    r = await client.get("/api/review/queue")
    assert str(card.id) not in [c["card_id"] for c in r.json()["cards"]]

    r = await client.post("/api/review/unsuspend", json={"card_id": str(card.id)})
    assert r.status_code == 200

    r = await client.get("/api/review/queue")
    body = r.json()
    assert body["due_count"] == 1
    assert str(card.id) in [c["card_id"] for c in body["cards"]]


@pytest.mark.asyncio
async def test_suspended_card_never_returns_as_new(client, db_session):
    # A card suspended without ever being due must not resurface as new either.
    card = await _seed_card(db_session)
    await _register(client)
    r = await client.post("/api/review/suspend", json={"card_id": str(card.id)})
    assert r.status_code == 200
    r = await client.get("/api/review/queue")
    ids = [c["card_id"] for c in r.json()["cards"]]
    assert str(card.id) not in ids


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_suspend_requires_auth(client):
    r = await client.post("/api/review/suspend", json={"card_id": str(uuid.uuid4())})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_suspend_nonexistent_card_returns_404(client, db_session):
    await _register(client)
    r = await client.post("/api/review/suspend", json={"card_id": str(uuid.uuid4())})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_unsuspend_nonexistent_card_returns_404(client, db_session):
    await _register(client)
    r = await client.post("/api/review/unsuspend", json={"card_id": str(uuid.uuid4())})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_suspend_without_review_creates_fsrs_good_state(client, db_session):
    card = await _seed_card(db_session)
    uid = await _register(client)
    now = datetime.now(timezone.utc)

    r = await client.post("/api/review/suspend", json={"card_id": str(card.id)})
    assert r.status_code == 200

    review = await db_session.get(Review, (uid, card.id))
    assert review is not None
    assert review.suspended is True
    # FSRS state must equal "a brand-new card graded Good" — same path as grade.py.
    # (due derives from the server's request-time now(); compare with tolerance.)
    fsrs2, _log = apply(SCHEDULER, new_fsrs_card(now), 3, now)
    fields = review_fields_from_card(fsrs2)
    assert review.state == fields["state"]
    assert review.stability == fields["stability"]
    assert review.difficulty == fields["difficulty"]
    assert abs((review.due - fields["due"]).total_seconds()) < 5.0
    assert review.last_reviewed is not None
    # No points / no review log: suspension is not a graded review.
    logs = (
        await db_session.execute(
            ReviewLog.__table__.select().where(
                ReviewLog.user_id == uid, ReviewLog.card_id == card.id
            )
        )
    ).all()
    assert logs == []


@pytest.mark.asyncio
async def test_suspend_existing_review_keeps_fsrs_state(client, db_session):
    card = await _seed_card(db_session)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    db_session.add(Review(
        user_id=uid, card_id=card.id, due=now - timedelta(hours=1),
        stability=4.2, difficulty=5.5, reps=3, lapses=0, state=1,
        last_reviewed=now - timedelta(days=1),
    ))
    await db_session.flush()

    r = await client.post("/api/review/suspend", json={"card_id": str(card.id)})
    assert r.status_code == 200
    review = await db_session.get(Review, (uid, card.id))
    assert review.suspended is True
    assert review.reps == 3
    assert review.stability == 4.2


@pytest.mark.asyncio
async def test_list_suspended_returns_meta_and_pagination(client, db_session):
    c1 = await _seed_card(db_session, term="alpha")
    c2 = await _seed_card(db_session, term="beta")
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    for i, card in enumerate((c1, c2)):
        db_session.add(Review(
            user_id=uid, card_id=card.id, due=now,
            stability=1.0, difficulty=5.0, reps=1, lapses=0, state=1,
            last_reviewed=now - timedelta(days=1 + i), suspended=True,
        ))
    await db_session.flush()

    r = await client.get("/api/review/suspended")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    items = {i["card_id"]: i for i in body["items"]}
    assert set(items) == {str(c1.id), str(c2.id)}
    it = items[str(c1.id)]
    assert it["term"] == "alpha"
    assert it["template"] == "term"
    assert it["book_title"] == "Test Book"
    assert it["section_label"] == "Unit 1"
    assert it["suspended_at"] is not None
    assert it["book_slug"]

    r = await client.get("/api/review/suspended?limit=1&offset=1")
    body = r.json()
    assert body["total"] == 2
    assert len(body["items"]) == 1

    # Unsuspended cards drop out of the list.
    await client.post("/api/review/unsuspend", json={"card_id": str(c1.id)})
    r = await client.get("/api/review/suspended")
    body = r.json()
    assert body["total"] == 1
    assert str(c1.id) not in [i["card_id"] for i in body["items"]]


# ---------------------------------------------------------------------------
# Migration 0004 upgrade/downgrade
# ---------------------------------------------------------------------------


def _alembic_cfg():
    return Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))


def _columns(engine, table="review"):
    insp = inspect(engine)
    return {c["name"] for c in insp.get_columns(table)}


def _indexes(engine, table="review"):
    insp = inspect(engine)
    return {i["name"] for i in insp.get_indexes(table)}


def test_migration_0004_upgrade_downgrade(migrated_schema):
    cfg = _alembic_cfg()
    # At head: column + index exist.
    assert "suspended" in _columns(migrated_schema)
    assert "ix_review_user_suspended" in _indexes(migrated_schema)

    command.downgrade(cfg, "0003")
    assert "suspended" not in _columns(migrated_schema)
    assert "ix_review_user_suspended" not in _indexes(migrated_schema)

    command.upgrade(cfg, "head")
    assert "suspended" in _columns(migrated_schema)
    assert "ix_review_user_suspended" in _indexes(migrated_schema)

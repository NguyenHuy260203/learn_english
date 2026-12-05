import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select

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


async def _seed_card(db):
    book = Book(
        id=uuid.uuid4(), slug=f"b-{uuid.uuid4()}", title="B", track="collocation",
        grouping_label="Unit", importer="x", source_file="x", order=1,
    )
    sec = Section(id=uuid.uuid4(), book_id=book.id, order=1, label="Unit 1", title="U")
    db.add_all([book, sec])
    await db.flush()
    item = Item(
        id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=0,
        kind="word", term="t0", payload={"definition_vi": "d"},
    )
    db.add(item)
    await db.flush()
    card = Card(id=uuid.uuid4(), item_id=item.id, template="term", order=0)
    db.add(card)
    await db.flush()
    return card


async def _count(db, model, user_id, card_id):
    q = select(func.count()).select_from(model).where(
        model.user_id == user_id, model.card_id == card_id
    )
    return (await db.execute(q)).scalar_one()


@pytest.mark.asyncio
async def test_grade_new_card_creates_review_and_log(client, db_session):
    card = await _seed_card(db_session)
    uid = await _register(client)
    r = await client.post(
        "/api/review/grade", json={"card_id": str(card.id), "rating": 3, "duration_ms": 1200}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["is_new_introduced"] is True
    assert body["reps"] == 1
    assert body["lapses"] == 0
    due = datetime.fromisoformat(body["due"])
    assert due > datetime.now(timezone.utc)
    assert await _count(db_session, Review, uid, card.id) == 1
    assert await _count(db_session, ReviewLog, uid, card.id) == 1


@pytest.mark.asyncio
async def test_grade_again_marks_lapse(client, db_session):
    card = await _seed_card(db_session)
    await _register(client)
    r1 = await client.post("/api/review/grade", json={"card_id": str(card.id), "rating": 3})
    assert r1.status_code == 200
    r2 = await client.post("/api/review/grade", json={"card_id": str(card.id), "rating": 1})
    assert r2.status_code == 200
    body = r2.json()
    assert body["lapses"] == 1
    assert body["reps"] == 2
    assert body["is_new_introduced"] is False


@pytest.mark.asyncio
async def test_regrade_updates_not_duplicates_review(client, db_session):
    card = await _seed_card(db_session)
    uid = await _register(client)
    for _ in range(2):
        r = await client.post("/api/review/grade", json={"card_id": str(card.id), "rating": 3})
        assert r.status_code == 200
    assert r.json()["reps"] == 2
    assert await _count(db_session, Review, uid, card.id) == 1
    assert await _count(db_session, ReviewLog, uid, card.id) == 2


@pytest.mark.asyncio
async def test_grade_unknown_card_404(client):
    await _register(client)
    r = await client.post("/api/review/grade", json={"card_id": str(uuid.uuid4()), "rating": 3})
    assert r.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("rating", [0, 5, "x"])
async def test_grade_invalid_rating_422(client, db_session, rating):
    card = await _seed_card(db_session)
    await _register(client)
    r = await client.post("/api/review/grade", json={"card_id": str(card.id), "rating": rating})
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_grade_requires_auth_401(client):
    r = await client.post(
        "/api/review/grade", json={"card_id": str(uuid.uuid4()), "rating": 3}
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_grade_concurrent_new_insert_falls_back_to_update(client, db_session, monkeypatch):
    """Forces the IntegrityError backstop: the existence check is blinded (returns
    None) although the row exists. Does not cover true multi-connection races."""
    from app.review.fsrs import new_fsrs_card, review_fields_from_card

    card = await _seed_card(db_session)
    uid = await _register(client)
    now = datetime.now(timezone.utc)
    f = review_fields_from_card(new_fsrs_card(now))
    db_session.add(Review(user_id=uid, card_id=card.id, reps=1, lapses=0, **f))
    await db_session.commit()
    db_session.expunge_all()

    real_get = db_session.get
    calls = {"n": 0}

    async def blind_get(model, ident, *a, **kw):
        if model is Review and calls["n"] == 0:
            calls["n"] += 1
            return None
        return await real_get(model, ident, *a, **kw)

    monkeypatch.setattr(db_session, "get", blind_get)
    r = await client.post("/api/review/grade", json={"card_id": str(card.id), "rating": 3})
    assert r.status_code == 200
    assert r.json()["reps"] == 2
    assert r.json()["is_new_introduced"] is False
    assert await _count(db_session, Review, uid, card.id) == 1
    assert await _count(db_session, ReviewLog, uid, card.id) == 1


@pytest.mark.asyncio
async def test_grade_log_values_persisted(client, db_session):
    card = await _seed_card(db_session)
    uid = await _register(client)
    r = await client.post(
        "/api/review/grade", json={"card_id": str(card.id), "rating": 2, "duration_ms": 777}
    )
    log = (await db_session.execute(
        select(ReviewLog).where(ReviewLog.user_id == uid, ReviewLog.card_id == card.id)
    )).scalar_one()
    assert log.rating == 2
    assert log.reviewed_at.tzinfo is not None
    assert log.state == r.json()["state"]
    assert log.duration_ms == 777


@pytest.mark.asyncio
async def test_grade_first_again_counts_as_lapse(client, db_session):
    card = await _seed_card(db_session)
    await _register(client)
    r = await client.post("/api/review/grade", json={"card_id": str(card.id), "rating": 1})
    assert r.status_code == 200
    assert r.json()["lapses"] == 1
    assert r.json()["reps"] == 1


@pytest.mark.asyncio
async def test_grade_user_isolation(client, db_session):
    card = await _seed_card(db_session)
    a = await _register(client)
    ra = await client.post("/api/review/grade", json={"card_id": str(card.id), "rating": 3})
    assert ra.status_code == 200
    b = await _register(client)  # switches session cookie to user B
    rb = await client.post("/api/review/grade", json={"card_id": str(card.id), "rating": 3})
    assert rb.status_code == 200
    assert rb.json()["is_new_introduced"] is True
    rows = (await db_session.execute(
        select(Review).where(Review.card_id == card.id)
    )).scalars().all()
    assert {r.user_id for r in rows} == {a, b}
    assert all(r.reps == 1 for r in rows)

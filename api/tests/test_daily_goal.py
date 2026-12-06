"""Task 2 (Study UX v2): daily goal bonus + streak; pace no longer caps the queue.

Covers:
- daily_target_for(pace) mapping (chill=5, standard=10, hardcore=20, fallback 10)
- maybe_award_daily_bonus: PointEvent type='daily_goal' exactly once per local day
- daily_streak: consecutive local days with a daily_goal event
- queue: new cards fill page room regardless of remaining budget
- CountsOut: reviews_today / daily_target / daily_met / streak_days
- I-1 carry fix: due_now/learning exclude suspended cards
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa

from app.config import settings
from app.models.book import Book, Section
from app.models.gamification import PointEvent
from app.models.item import Card, Item
from app.models.review import Review, ReviewLog
from app.models.user import User
from app.review.budget import (
    daily_streak,
    daily_target_for,
    maybe_award_daily_bonus,
    reviews_today_count,
)
from app.security import hash_password

PW = "correct-horse-battery"
UTC = timezone.utc
NOW = datetime.now(UTC)
YESTERDAY = NOW - timedelta(days=1)  # same local clock time, previous local day (no DST)


async def _register(client, pace="standard"):
    r = await client.post(
        "/api/auth/register",
        json={"email": f"{uuid.uuid4()}@example.com", "password": PW},
    )
    assert r.status_code == 201
    uid = uuid.UUID(r.json()["id"])
    if pace != "standard":
        r = await client.patch("/api/me/pace", json={"pace": pace})
        assert r.status_code == 200
    return uid


async def _seed_cards(db, n):
    book = Book(
        id=uuid.uuid4(), slug=f"b-{uuid.uuid4()}", title="B", track="collocation",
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
    return cards


async def _grade(client, card, rating=3):
    r = await client.post(
        "/api/review/grade", json={"card_id": str(card.id), "rating": rating}
    )
    assert r.status_code == 200
    return r.json()


async def _daily_goal_events(db, user_id):
    rows = await db.execute(
        sa.select(PointEvent).where(
            PointEvent.user_id == user_id, PointEvent.type == "daily_goal"
        )
    )
    return list(rows.scalars())


async def _user_points(db, user_id) -> int:
    return (await db.scalar(sa.select(User.points_total).where(User.id == user_id))) or 0


def test_daily_target_for_pace_mapping():
    assert daily_target_for("chill") == 5
    assert daily_target_for("standard") == 10
    assert daily_target_for("hardcore") == 20
    assert daily_target_for("unknown-pace") == 10  # fallback


@pytest.mark.asyncio
async def test_bonus_awarded_once_at_target(client, db_session):
    """chill target=5: grade 5 new cards -> exactly 1 daily_goal event, +POINTS_DAILY_BONUS."""
    cards = await _seed_cards(db_session, 6)
    uid = await _register(client, pace="chill")

    for c in cards[:5]:
        await _grade(client, c)

    events = await _daily_goal_events(db_session, uid)
    assert len(events) == 1
    assert events[0].points == settings.POINTS_DAILY_BONUS
    expected = 5 * settings.POINTS_PER_NEW_CARD + settings.POINTS_DAILY_BONUS
    assert await _user_points(db_session, uid) == expected


@pytest.mark.asyncio
async def test_bonus_not_awarded_twice_same_day(client, db_session):
    cards = await _seed_cards(db_session, 6)
    uid = await _register(client, pace="chill")
    for c in cards[:5]:
        await _grade(client, c)
    # 6th grade the same day: no second event
    await _grade(client, cards[5])
    events = await _daily_goal_events(db_session, uid)
    assert len(events) == 1
    expected = 6 * settings.POINTS_PER_NEW_CARD + settings.POINTS_DAILY_BONUS
    assert await _user_points(db_session, uid) == expected


@pytest.mark.asyncio
async def test_no_bonus_below_target(client, db_session):
    cards = await _seed_cards(db_session, 4)
    uid = await _register(client, pace="chill")
    for c in cards[:4]:
        await _grade(client, c)
    assert await _daily_goal_events(db_session, uid) == []
    assert await _user_points(db_session, uid) == 4 * settings.POINTS_PER_NEW_CARD


@pytest.mark.asyncio
async def test_bonus_awards_on_existing_card_path_too(client, db_session):
    """Re-grading an already-introduced card also counts toward the daily goal."""
    cards = await _seed_cards(db_session, 5)
    uid = await _register(client, pace="chill")
    for c in cards:
        await _grade(client, c)  # 5 new grades -> meets target on the last one
    assert len(await _daily_goal_events(db_session, uid)) == 1
    # grade an existing card again -> still exactly 1 event
    await _grade(client, cards[0])
    assert len(await _daily_goal_events(db_session, uid)) == 1


@pytest.mark.asyncio
async def test_two_days_two_events_streak_two(db_session):
    """5 grades yesterday + 5 today -> 2 events (one per day), streak_days == 2."""
    user = User(id=uuid.uuid4(), email=f"{uuid.uuid4()}@x.io", password_hash="x",
                pace="chill", points_total=0)
    db_session.add(user)
    cards = await _seed_cards(db_session, 10)
    await db_session.flush()

    for c in cards[:5]:
        db_session.add(ReviewLog(
            id=uuid.uuid4(), user_id=user.id, card_id=c.id, rating=3,
            reviewed_at=YESTERDAY,
        ))
    await db_session.flush()
    await maybe_award_daily_bonus(db_session, user, YESTERDAY)

    for c in cards[5:]:
        db_session.add(ReviewLog(
            id=uuid.uuid4(), user_id=user.id, card_id=c.id, rating=3,
            reviewed_at=NOW,
        ))
    await db_session.flush()
    await maybe_award_daily_bonus(db_session, user, NOW)

    events = await _daily_goal_events(db_session, user.id)
    assert len(events) == 2
    assert await daily_streak(db_session, user.id, NOW) == 2


@pytest.mark.asyncio
async def test_streak_starts_from_yesterday_when_today_missing(db_session):
    user = User(id=uuid.uuid4(), email=f"{uuid.uuid4()}@x.io", password_hash="x",
                pace="chill", points_total=0)
    db_session.add(user)
    cards = await _seed_cards(db_session, 5)
    for c in cards:
        db_session.add(ReviewLog(
            id=uuid.uuid4(), user_id=user.id, card_id=c.id, rating=3,
            reviewed_at=YESTERDAY,
        ))
    await db_session.flush()
    await maybe_award_daily_bonus(db_session, user, YESTERDAY)
    # nothing yet today: streak still counts yesterday
    assert await daily_streak(db_session, user.id, NOW) == 1


@pytest.mark.asyncio
async def test_streak_zero_without_events(db_session):
    user = User(id=uuid.uuid4(), email=f"{uuid.uuid4()}@x.io", password_hash="x",
                pace="standard", points_total=0)
    db_session.add(user)
    await db_session.flush()
    assert await daily_streak(db_session, user.id, NOW) == 0


@pytest.mark.asyncio
async def test_streak_breaks_on_gap(db_session):
    """daily_goal two days ago but not yesterday -> streak 0 (today missing too)."""
    user = User(id=uuid.uuid4(), email=f"{uuid.uuid4()}@x.io", password_hash="x",
                pace="chill", points_total=0)
    db_session.add(user)
    await db_session.flush()
    two_days_ago = NOW - timedelta(days=2)
    db_session.add(PointEvent(
        id=uuid.uuid4(), user_id=user.id, type="daily_goal",
        points=settings.POINTS_DAILY_BONUS, created_at=two_days_ago,
    ))
    await db_session.flush()
    assert await daily_streak(db_session, user.id, NOW) == 0


@pytest.mark.asyncio
async def test_reviews_today_counts_today_logs_only(db_session):
    user = User(id=uuid.uuid4(), email=f"{uuid.uuid4()}@x.io", password_hash="x",
                pace="standard", points_total=0)
    db_session.add(user)
    cards = await _seed_cards(db_session, 3)
    for c, at in zip(cards, [YESTERDAY, NOW, NOW]):
        db_session.add(ReviewLog(
            id=uuid.uuid4(), user_id=user.id, card_id=c.id, rating=3, reviewed_at=at,
        ))
    await db_session.flush()
    assert await reviews_today_count(db_session, user.id, NOW) == 2


@pytest.mark.asyncio
async def test_queue_new_not_capped_by_budget(client, db_session):
    """chill (budget 5) with 8 fresh cards and 0 due: all 8 are served."""
    cards = await _seed_cards(db_session, 8)
    await _register(client, pace="chill")
    body = (await client.get("/api/review/queue")).json()
    new = [c for c in body["cards"] if c["is_new"]]
    assert len(new) == 8
    assert body["new_remaining"] == 5  # budget still reported for display
    assert body["due_count"] == 0
    assert {c["card_id"] for c in new} == {str(c.id) for c in cards}


@pytest.mark.asyncio
async def test_counts_extended_fields_fresh_user(client, db_session):
    await _register(client)
    body = (await client.get("/api/review/counts")).json()
    assert body["reviews_today"] == 0
    assert body["daily_target"] == 10
    assert body["daily_met"] is False
    assert body["streak_days"] == 0


@pytest.mark.asyncio
async def test_counts_daily_met_and_streak_after_target(client, db_session):
    cards = await _seed_cards(db_session, 6)
    uid = await _register(client, pace="chill")
    for c in cards[:5]:
        await _grade(client, c)
    body = (await client.get("/api/review/counts")).json()
    assert body["reviews_today"] == 5
    assert body["daily_target"] == 5
    assert body["daily_met"] is True
    assert body["streak_days"] == 1
    # a 6th review: met stays true, reviews_today grows
    await _grade(client, cards[5])
    body = (await client.get("/api/review/counts")).json()
    assert body["reviews_today"] == 6
    assert body["daily_met"] is True


@pytest.mark.asyncio
async def test_counts_due_and_learning_exclude_suspended(client, db_session):
    """I-1 carry fix: suspended cards are not due and not learning."""
    cards = await _seed_cards(db_session, 2)
    uid = await _register(client)
    now = datetime.now(UTC)
    db_session.add(Review(
        user_id=uid, card_id=cards[0].id, due=now - timedelta(hours=1),
        stability=1.0, difficulty=5.0, reps=1, lapses=0, state=2,
        last_reviewed=now - timedelta(days=1), suspended=True,
    ))
    db_session.add(Review(
        user_id=uid, card_id=cards[1].id, due=now - timedelta(hours=1),
        stability=1.0, difficulty=5.0, reps=1, lapses=0, state=1,
        last_reviewed=now - timedelta(days=1), suspended=False,
    ))
    await db_session.flush()
    body = (await client.get("/api/review/counts")).json()
    assert body["due_now"] == 1
    assert body["learning"] == 1


@pytest.mark.asyncio
async def test_bonus_awarded_on_concurrent_first_grade_fallback(client, db_session):
    """I-2.1: a concurrent first-grade race routes grade_card through the
    IntegrityError fallback (_grade_existing); the daily bonus must still be
    awarded there.

    Deterministic race simulation, entirely inside the request session's
    transaction (no cross-connection locks):
    - the "rival winner's" rows (Review + target-reaching ReviewLogs) are seeded
      in the same transaction;
    - an interceptor on db_session.get hides the rival Review row from the
      initial lookup — exactly what happens when a concurrent transaction wins
      the INSERT race and this request's first read misses it;
    - the new-card INSERT therefore hits the real unique-constraint
      IntegrityError at commit time, and the real except-branch runs.
    """
    cards = await _seed_cards(db_session, 5)
    card = cards[0]
    user = User(id=uuid.uuid4(), email=f"{uuid.uuid4()}@x.io",
                password_hash=hash_password(PW), pace="chill", points_total=0)
    db_session.add(user)
    await db_session.flush()  # user first: UoW doesn't infer User->Review order
    now = datetime.now(UTC)
    # Rival winner of the race: their committed Review row + ReviewLogs putting
    # reviews_today at the chill target (5).
    db_session.add(Review(
        user_id=user.id, card_id=card.id, due=now + timedelta(days=1),
        stability=1.0, difficulty=5.0, reps=1, lapses=0, state=1,
        last_reviewed=now,
    ))
    for c in cards:
        db_session.add(ReviewLog(
            id=uuid.uuid4(), user_id=user.id, card_id=c.id, rating=3,
            reviewed_at=now,
        ))
    await db_session.flush()
    # Commit to the OUTER fixture transaction: the rival's race-winning state
    # must survive the app's db.rollback() inside the fallback (with
    # join_transaction_mode="create_savepoint", commit() only releases this
    # request's savepoint; the fixture teardown still rolls everything back).
    await db_session.commit()

    # Hide the rival Review row from the initial db.get only — the re-fetch
    # inside the fallback (after rollback) must find it. Capture the key now:
    # after the app's rollback the ORM user is expired and touching attributes
    # inside the interceptor would trigger an implicit async refresh.
    rival_key = (user.id, card.id)
    real_get = db_session.get

    async def get_hiding_rival_row(*args, **kwargs):
        if args[:2] == (Review, rival_key):
            get_hiding_rival_row.called = True
            if not get_hiding_rival_row.raced:
                get_hiding_rival_row.raced = True
                return None
        return await real_get(*args, **kwargs)

    get_hiding_rival_row.raced = False
    get_hiding_rival_row.called = False
    db_session.get = get_hiding_rival_row  # type: ignore[method-assign]

    r = await client.post("/api/auth/login",
                          json={"email": user.email, "password": PW})
    assert r.status_code == 200, r.text

    r = await client.post(
        "/api/review/grade", json={"card_id": str(card.id), "rating": 3}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["is_new_introduced"] is False  # went through _grade_existing
    assert get_hiding_rival_row.called, "interceptor never saw the rival lookup"

    # The fallback path awarded the daily bonus exactly once.
    events = await _daily_goal_events(db_session, user.id)
    assert len(events) == 1
    assert events[0].points == settings.POINTS_DAILY_BONUS
    # new-card points were NOT re-awarded on the fallback (the rival's grade
    # points belong to the rival's transaction); the bonus is the only extra.
    assert await _user_points(db_session, user.id) == settings.POINTS_DAILY_BONUS

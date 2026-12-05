import uuid
from datetime import datetime, timezone

import sqlalchemy as sa

from app.config import settings
from app.gamification.goals import complete_goal
from app.gamification.service import award_new_card
from app.gamification.week import week_start_for
from app.models import Book, Card, Item, Section
from app.models.gamification import PointEvent, WeeklyGoal
from app.models.user import User

NOW = datetime(2026, 12, 9, 3, 0, tzinfo=timezone.utc)
WS = week_start_for(NOW, settings.TZ)
PPNC = settings.POINTS_PER_NEW_CARD


async def _user(db):
    u = User(id=uuid.uuid4(), email=f"{uuid.uuid4()}@x.io", password_hash="h",
             pace="standard", points_total=0)
    db.add(u)
    await db.flush()
    return u


async def _card(db):
    slug = str(uuid.uuid4())
    book = Book(id=uuid.uuid4(), slug=slug, title=slug, track="collocation",
                importer="x", source_file="x.json", order=0)
    sec = Section(id=uuid.uuid4(), book_id=book.id, order=1, label="Unit 1", title="One")
    db.add_all([book, sec])
    await db.flush()
    item = Item(id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=0,
                kind="word", term="t", payload={})
    db.add(item)
    await db.flush()
    card = Card(id=uuid.uuid4(), item_id=item.id, template="front", order=0)
    db.add(card)
    await db.flush()
    return book, card


async def _goal(db, user, book_id, achieved=0, target=10):
    g = WeeklyGoal(id=uuid.uuid4(), user_id=user.id, week_start=WS, scope_type="book",
                   scope_ref={"book_id": str(book_id)}, target_new_cards=target,
                   achieved_new_cards=achieved, status="active")
    db.add(g)
    await db.flush()
    return g


async def _events(db, user, type_):
    r = await db.execute(sa.select(PointEvent).where(
        PointEvent.user_id == user.id, PointEvent.type == type_))
    return list(r.scalars())


async def test_no_goal_awards_base_only(db_session):
    u = await _user(db_session)
    _, card = await _card(db_session)
    await award_new_card(db_session, u, card.id, NOW)
    evs = await _events(db_session, u, "new_card")
    assert len(evs) == 1 and evs[0].points == PPNC
    assert evs[0].meta == {"card_id": str(card.id)}
    assert u.points_total == PPNC


async def test_in_scope_increments(db_session):
    u = await _user(db_session)
    book, card = await _card(db_session)
    g = await _goal(db_session, u, book.id)
    await award_new_card(db_session, u, card.id, NOW)
    assert g.achieved_new_cards == 1 and g.status == "active"
    assert u.points_total == PPNC


async def test_out_of_scope_unchanged(db_session):
    u = await _user(db_session)
    _, card = await _card(db_session)
    other, _ = await _card(db_session)
    g = await _goal(db_session, u, other.id)
    await award_new_card(db_session, u, card.id, NOW)
    assert g.achieved_new_cards == 0
    assert u.points_total == PPNC
    assert len(await _events(db_session, u, "new_card")) == 1


async def test_completion_then_no_double_award(db_session):
    u = await _user(db_session)
    book, card = await _card(db_session)
    g = await _goal(db_session, u, book.id, achieved=9, target=10)
    await award_new_card(db_session, u, card.id, NOW)
    assert g.status == "completed"
    bonus = await _events(db_session, u, "goal_bonus")
    assert len(bonus) == 1
    streak = sum(e.points for e in await _events(db_session, u, "streak"))
    total = PPNC + settings.GOAL_COMPLETION_BONUS + streak
    assert u.points_total == total

    await award_new_card(db_session, u, card.id, NOW)
    assert len(await _events(db_session, u, "goal_bonus")) == 1
    assert u.points_total == total + PPNC
    assert g.achieved_new_cards == 10


async def test_complete_goal_guard_idempotent(db_session):
    u = await _user(db_session)
    book, _ = await _card(db_session)
    g = await _goal(db_session, u, book.id, achieved=10, target=10)
    await complete_goal(db_session, u, g, NOW)
    total = u.points_total
    await complete_goal(db_session, u, g, NOW)
    assert u.points_total == total
    assert len(await _events(db_session, u, "goal_bonus")) == 1

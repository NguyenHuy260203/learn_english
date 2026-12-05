import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
import sqlalchemy as sa
from fastapi import HTTPException
from pydantic import ValidationError

from app.config import settings
from app.gamification.goals import complete_goal, get_current_state, set_weekly_goal
from app.gamification.week import week_start_for
from app.models.gamification import PointEvent, UserStreak, WeeklyGoal
from app.models.user import User
from app.schemas.gamification import GoalIn

NOW = datetime(2026, 12, 9, 3, 0, tzinfo=timezone.utc)
WS = week_start_for(NOW, settings.TZ)
BID = str(uuid.uuid4())


async def _user(db, pace="standard"):
    u = User(id=uuid.uuid4(), email=f"{uuid.uuid4()}@x.io", password_hash="h",
             pace=pace, points_total=0)
    db.add(u)
    await db.flush()
    return u


def _in(target=10, ref=None, st="book"):
    return GoalIn(scope_type=st, scope_ref=ref if ref is not None else {"book_id": BID}, target_new_cards=target)


async def _events(db, user, type_):
    r = await db.execute(sa.select(PointEvent).where(
        PointEvent.user_id == user.id, PointEvent.type == type_))
    return list(r.scalars())


async def _goal(db, user, achieved=0, target=10, status="active"):
    g = WeeklyGoal(id=uuid.uuid4(), user_id=user.id, week_start=WS, scope_type="book",
                   scope_ref={"book_id": BID}, target_new_cards=target,
                   achieved_new_cards=achieved, status=status)
    db.add(g)
    await db.flush()
    return g


def test_goal_in_rejects_zero_target():
    with pytest.raises(ValidationError):
        _in(target=0)


async def test_set_new_goal(db_session):
    u = await _user(db_session)
    out = await set_weekly_goal(db_session, u, NOW, _in(12))
    assert out.status == "active" and out.achieved_new_cards == 0
    assert out.week_start == WS and out.target_new_cards == 12


async def test_edit_active_keeps_achieved(db_session):
    u = await _user(db_session)
    await _goal(db_session, u, achieved=4, target=10)
    sid = str(uuid.uuid4())
    out = await set_weekly_goal(db_session, u, NOW, _in(20, {"section_id": sid}, "section"))
    assert out.achieved_new_cards == 4 and out.target_new_cards == 20
    assert out.scope_type == "section" and out.scope_ref == {"section_id": sid}
    assert out.status == "active"


async def test_edit_dropping_target_completes(db_session):
    u = await _user(db_session)
    await _goal(db_session, u, achieved=5, target=10)
    out = await set_weekly_goal(db_session, u, NOW, _in(5))
    assert out.status == "completed" and out.completed_at == NOW
    evs = await _events(db_session, u, "goal_bonus")
    assert len(evs) == 1 and evs[0].points == settings.GOAL_COMPLETION_BONUS
    assert u.points_total == settings.GOAL_COMPLETION_BONUS


async def test_reset_completed_409(db_session):
    u = await _user(db_session)
    await _goal(db_session, u, achieved=10, target=10, status="completed")
    with pytest.raises(HTTPException) as e:
        await set_weekly_goal(db_session, u, NOW, _in(30))
    assert e.value.status_code == 409


@pytest.mark.parametrize("st,ref", [
    ("book", {}), ("book", {"book_id": "nope"}), ("book", {"book_id": 5}),
    ("section", {"book_id": BID}), ("section", {"section_id": "x"}),
    ("cardset", {}), ("cardset", {"card_ids": "abc"}), ("cardset", {"card_ids": [1]}),
])
async def test_malformed_scope_ref_422(db_session, st, ref):
    u = await _user(db_session)
    with pytest.raises(HTTPException) as e:
        await set_weekly_goal(db_session, u, NOW, _in(5, ref, st))
    assert e.value.status_code == 422


async def test_scope_ref_uuid_canonicalized(db_session):
    u = await _user(db_session)
    bid = uuid.uuid4()
    out = await set_weekly_goal(db_session, u, NOW, _in(5, {"book_id": str(bid).upper()}, "book"))
    assert out.scope_ref["book_id"] == str(bid)
    g = (await db_session.execute(sa.select(WeeklyGoal).where(WeeklyGoal.user_id == u.id))).scalar_one()
    assert g.scope_ref["book_id"] == str(bid)


async def test_cardset_canonicalized_and_rejects_non_uuid(db_session):
    u = await _user(db_session)
    cid = uuid.uuid4()
    out = await set_weekly_goal(db_session, u, NOW, _in(5, {"card_ids": [cid.hex]}, "cardset"))
    assert out.scope_ref["card_ids"] == [str(cid)]
    u2 = await _user(db_session)
    with pytest.raises(HTTPException) as e:
        await set_weekly_goal(db_session, u2, NOW, _in(5, {"card_ids": ["not-a-uuid"]}, "cardset"))
    assert e.value.status_code == 422


async def test_cardset_valid(db_session):
    u = await _user(db_session)
    out = await set_weekly_goal(db_session, u, NOW, _in(5, {"card_ids": [BID]}, "cardset"))
    assert out.scope_type == "cardset"


async def test_complete_first_time(db_session):
    u = await _user(db_session)
    g = await _goal(db_session, u)
    await complete_goal(db_session, u, g, NOW)
    s = await db_session.get(UserStreak, u.id)
    assert (s.current_weeks, s.best_weeks, s.last_completed_week) == (1, 1, WS)
    assert await _events(db_session, u, "streak") == []
    assert len(await _events(db_session, u, "goal_bonus")) == 1
    assert g.status == "completed" and u.points_total == settings.GOAL_COMPLETION_BONUS


async def test_complete_consecutive(db_session):
    u = await _user(db_session)
    db_session.add(UserStreak(user_id=u.id, current_weeks=1, best_weeks=1,
                              last_completed_week=WS - timedelta(days=7)))
    g = await _goal(db_session, u)
    await complete_goal(db_session, u, g, NOW)
    s = await db_session.get(UserStreak, u.id)
    assert s.current_weeks == 2 and s.best_weeks == 2
    extra = round(settings.GOAL_COMPLETION_BONUS * settings.STREAK_STEP)
    evs = await _events(db_session, u, "streak")
    assert len(evs) == 1 and evs[0].points == extra
    assert u.points_total == settings.GOAL_COMPLETION_BONUS + extra


async def test_complete_gap_restarts(db_session):
    u = await _user(db_session)
    db_session.add(UserStreak(user_id=u.id, current_weeks=5, best_weeks=5,
                              last_completed_week=WS - timedelta(days=14)))
    g = await _goal(db_session, u)
    await complete_goal(db_session, u, g, NOW)
    s = await db_session.get(UserStreak, u.id)
    assert s.current_weeks == 1 and s.best_weeks == 5


async def test_streak_cap(db_session):
    u = await _user(db_session)
    db_session.add(UserStreak(user_id=u.id, current_weeks=50, best_weeks=50,
                              last_completed_week=WS - timedelta(days=7)))
    g = await _goal(db_session, u)
    await complete_goal(db_session, u, g, NOW)
    capped = round(settings.GOAL_COMPLETION_BONUS * (settings.STREAK_CAP - 1))
    evs = await _events(db_session, u, "streak")
    assert len(evs) == 1 and evs[0].points == capped
    assert u.points_total == settings.GOAL_COMPLETION_BONUS + capped


async def test_state_no_goal(db_session):
    u = await _user(db_session, pace="hardcore")
    st = await get_current_state(db_session, u, NOW)
    assert st.reminder is True and st.goal is None and st.week_start == WS
    assert st.suggested_target == settings.NEW_PER_DAY["hardcore"] * 7
    assert (st.streak.current_weeks, st.streak.best_weeks, st.streak.active) == (0, 0, False)


async def test_state_with_goal(db_session):
    u = await _user(db_session)
    g = await _goal(db_session, u, achieved=3, target=9)
    st = await get_current_state(db_session, u, NOW)
    assert st.reminder is False and st.goal.id == g.id
    assert st.goal.achieved_new_cards == 3 and st.goal.target_new_cards == 9


@pytest.mark.parametrize("delta,expected", [(0, True), (7, True), (14, False)])
async def test_state_streak_active(db_session, delta, expected):
    u = await _user(db_session)
    db_session.add(UserStreak(user_id=u.id, current_weeks=2, best_weeks=3,
                              last_completed_week=WS - timedelta(days=delta)))
    await db_session.flush()
    st = await get_current_state(db_session, u, NOW)
    assert st.streak.active is expected and st.streak.best_weeks == 3

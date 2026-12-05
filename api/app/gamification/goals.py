"""Weekly goal lifecycle. No commits here: callers own the transaction."""
import uuid
from datetime import datetime, timedelta

import sqlalchemy as sa
from fastapi import HTTPException

from app.config import settings
from app.gamification.week import week_start_for
from app.models.gamification import PointEvent, UserStreak, WeeklyGoal
from app.models.user import User
from app.schemas.gamification import CurrentStateOut, GoalIn, GoalOut, StreakOut


def _is_uuid(v: object) -> bool:
    if not isinstance(v, str):
        return False
    try:
        uuid.UUID(v)
    except ValueError:
        return False
    return True


def _validate_scope_ref(scope_type: str, ref: dict) -> None:
    if scope_type == "book":
        ok = _is_uuid(ref.get("book_id"))
    elif scope_type == "section":
        ok = _is_uuid(ref.get("section_id"))
    else:  # cardset
        ids = ref.get("card_ids")
        ok = isinstance(ids, list) and all(isinstance(i, str) for i in ids)
    if not ok:
        raise HTTPException(422, f"invalid scope_ref for scope_type '{scope_type}'")


async def _goal_for(db, user_id, ws) -> WeeklyGoal | None:
    return (await db.execute(
        sa.select(WeeklyGoal).where(WeeklyGoal.user_id == user_id,
                                    WeeklyGoal.week_start == ws)
    )).scalar_one_or_none()


async def complete_goal(db, user: User, goal: WeeklyGoal, now: datetime) -> None:
    """The single completion path: bonus + lazy streak. Does not commit."""
    if goal.status != "active":
        return
    goal.status = "completed"
    goal.completed_at = now
    bonus = settings.GOAL_COMPLETION_BONUS
    db.add(PointEvent(id=uuid.uuid4(), user_id=user.id, type="goal_bonus", points=bonus))

    streak = await db.get(UserStreak, user.id)
    if streak is None:
        streak = UserStreak(user_id=user.id, current_weeks=0, best_weeks=0,
                            last_completed_week=None)
        db.add(streak)
    prev_monday = goal.week_start - timedelta(days=7)
    if streak.last_completed_week == prev_monday:
        streak.current_weeks += 1
    else:
        streak.current_weeks = 1
    streak.best_weeks = max(streak.best_weeks, streak.current_weeks)
    streak.last_completed_week = goal.week_start

    multiplier = min(settings.STREAK_CAP,
                     1 + settings.STREAK_STEP * (streak.current_weeks - 1))
    streak_points = round(bonus * (multiplier - 1))
    if streak_points > 0:
        db.add(PointEvent(id=uuid.uuid4(), user_id=user.id, type="streak",
                          points=streak_points))
    user.points_total += bonus + max(streak_points, 0)


async def set_weekly_goal(db, user: User, now: datetime, data: GoalIn) -> GoalOut:
    _validate_scope_ref(data.scope_type, data.scope_ref)
    ws = week_start_for(now, settings.TZ)
    goal = await _goal_for(db, user.id, ws)
    if goal is None:
        goal = WeeklyGoal(id=uuid.uuid4(), user_id=user.id, week_start=ws,
                          scope_type=data.scope_type, scope_ref=data.scope_ref,
                          target_new_cards=data.target_new_cards,
                          achieved_new_cards=0, status="active")
        db.add(goal)
    elif goal.status == "completed":
        raise HTTPException(409, "goal already completed")
    else:
        goal.scope_type = data.scope_type
        goal.scope_ref = data.scope_ref
        goal.target_new_cards = data.target_new_cards
    if goal.achieved_new_cards >= goal.target_new_cards:
        await complete_goal(db, user, goal, now)
    await db.flush()
    return GoalOut.model_validate(goal)


async def get_current_state(db, user: User, now: datetime) -> CurrentStateOut:
    ws = week_start_for(now, settings.TZ)
    goal = await _goal_for(db, user.id, ws)
    streak = await db.get(UserStreak, user.id)
    if streak is None:
        s_out = StreakOut(current_weeks=0, best_weeks=0, active=False)
    else:
        last = streak.last_completed_week
        s_out = StreakOut(
            current_weeks=streak.current_weeks, best_weeks=streak.best_weeks,
            active=last is not None and last >= ws - timedelta(days=7))
    return CurrentStateOut(
        week_start=ws,
        goal=GoalOut.model_validate(goal) if goal else None,
        reminder=goal is None,
        suggested_target=settings.NEW_PER_DAY[user.pace] * 7,
        points_total=user.points_total,
        streak=s_out)

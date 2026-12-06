import uuid
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.gamification import PointEvent
from app.models.review import ReviewLog
from app.review.clock import day_window_utc


def daily_target_for(pace: str) -> int:
    """Daily review target from pace — mirrors settings.NEW_PER_DAY."""
    return settings.NEW_PER_DAY.get(pace, 10)


async def new_introduced_today(
    db: AsyncSession, user_id: UUID, now: datetime, tz_name: str
) -> int:
    """Cards whose first-ever ReviewLog falls in today's local window."""
    start, end = day_window_utc(now, tz_name)
    first = (
        sa.select(sa.func.min(ReviewLog.reviewed_at).label("first_at"))
        .where(ReviewLog.user_id == user_id)
        .group_by(ReviewLog.card_id)
        .subquery()
    )
    stmt = (
        sa.select(sa.func.count())
        .select_from(first)
        .where(first.c.first_at >= start, first.c.first_at < end)
    )
    return int(await db.scalar(stmt) or 0)


async def remaining_new_today(db: AsyncSession, user, now: datetime) -> int:
    introduced = await new_introduced_today(db, user.id, now, settings.TZ)
    return max(0, settings.NEW_PER_DAY[user.pace] - introduced)


async def reviews_today_count(
    db: AsyncSession, user_id: UUID, now: datetime
) -> int:
    """ReviewLogs in today's local day window (all grades count, not just new cards)."""
    start, end = day_window_utc(now, settings.TZ)
    stmt = (
        sa.select(sa.func.count())
        .select_from(ReviewLog)
        .where(
            ReviewLog.user_id == user_id,
            ReviewLog.reviewed_at >= start,
            ReviewLog.reviewed_at < end,
        )
    )
    return int(await db.scalar(stmt) or 0)


async def _has_daily_goal_event(db: AsyncSession, user_id: UUID, now: datetime) -> bool:
    start, end = day_window_utc(now, settings.TZ)
    stmt = (
        sa.select(sa.func.count())
        .select_from(PointEvent)
        .where(
            PointEvent.user_id == user_id,
            PointEvent.type == "daily_goal",
            PointEvent.created_at >= start,
            PointEvent.created_at < end,
        )
    )
    return int(await db.scalar(stmt) or 0) > 0


async def maybe_award_daily_bonus(
    db: AsyncSession, user, now: datetime
) -> None:
    """First time today that reviews_today >= daily_target: one PointEvent
    'daily_goal' + POINTS_DAILY_BONUS to points_total. No commits: the caller
    (grade path) owns the transaction."""
    if await reviews_today_count(db, user.id, now) < daily_target_for(user.pace):
        return
    if await _has_daily_goal_event(db, user.id, now):
        return
    db.add(PointEvent(
        id=uuid.uuid4(),
        user_id=user.id, type="daily_goal", points=settings.POINTS_DAILY_BONUS,
        meta={"pace": user.pace, "target": daily_target_for(user.pace)},
        created_at=now,  # explicit: day-boundary logic must not depend on commit time
    ))
    user.points_total += settings.POINTS_DAILY_BONUS


async def daily_streak(db: AsyncSession, user_id: UUID, now: datetime) -> int:
    """Consecutive local days ending today (or yesterday if today not yet met)
    that have at least one PointEvent type='daily_goal'."""
    tz = settings.TZ
    from zoneinfo import ZoneInfo

    today = now.astimezone(ZoneInfo(tz)).date()

    def window_for(day):
        start = datetime.combine(day, datetime.min.time(), tzinfo=ZoneInfo(tz))
        return start.astimezone(timezone.utc), (start + timedelta(days=1)).astimezone(timezone.utc)

    async def has_event(day):
        start, end = window_for(day)
        stmt = (
            sa.select(sa.func.count())
            .select_from(PointEvent)
            .where(
                PointEvent.user_id == user_id,
                PointEvent.type == "daily_goal",
                PointEvent.created_at >= start,
                PointEvent.created_at < end,
            )
        )
        return int(await db.scalar(stmt) or 0) > 0

    if not await has_event(today):
        if not await has_event(today - timedelta(days=1)):
            return 0
        day = today - timedelta(days=1)
    else:
        day = today
    streak = 0
    while await has_event(day):
        streak += 1
        day -= timedelta(days=1)
    return streak

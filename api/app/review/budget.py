from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.review import ReviewLog
from app.review.clock import day_window_utc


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

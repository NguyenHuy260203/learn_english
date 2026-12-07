"""Reset study progress ("danger zone"): wipe all review history for a user."""
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.gamification import PointEvent, UserStreak
from app.models.review import Review, ReviewLog
from app.models.user import User


async def reset_user_progress(db: AsyncSession, user: User) -> dict:
    """Xoá toàn bộ lịch sử học của user. KHÔNG đụng WeeklyGoal."""
    logs = await db.execute(delete(ReviewLog).where(ReviewLog.user_id == user.id))
    reviews = await db.execute(delete(Review).where(Review.user_id == user.id))
    points = await db.execute(delete(PointEvent).where(PointEvent.user_id == user.id))
    await db.execute(delete(UserStreak).where(UserStreak.user_id == user.id))
    user.points_total = 0
    await db.commit()
    return {
        "ok": True,
        "reviews_deleted": reviews.rowcount,
        "logs_deleted": logs.rowcount,
        "points_removed": points.rowcount,
    }

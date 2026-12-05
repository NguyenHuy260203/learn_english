"""Per-new-card award engine. No commits here: the caller owns the transaction."""
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.gamification.goals import _goal_for, complete_goal
from app.gamification.scope import card_in_scope
from app.gamification.week import week_start_for
from app.models.gamification import PointEvent
from app.models.user import User


async def award_new_card(db: AsyncSession, user: User, card_id: uuid.UUID,
                         now: datetime) -> None:
    pts = settings.POINTS_PER_NEW_CARD
    db.add(PointEvent(id=uuid.uuid4(), user_id=user.id, type="new_card",
                      points=pts, meta={"card_id": str(card_id)}))
    user.points_total += pts

    goal = await _goal_for(db, user.id, week_start_for(now, settings.TZ))
    if (goal is None or goal.status != "active"
            or not await card_in_scope(db, card_id, goal.scope_type, goal.scope_ref)):
        return
    goal.achieved_new_cards += 1
    if goal.achieved_new_cards >= goal.target_new_cards:
        await complete_goal(db, user, goal, now)

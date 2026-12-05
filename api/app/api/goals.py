from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.gamification.goals import get_current_state, set_weekly_goal
from app.schemas.gamification import CurrentStateOut, GoalIn, GoalOut

router = APIRouter(prefix="/goals", tags=["goals"])


@router.get("/current", response_model=CurrentStateOut)
async def current(
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurrentStateOut:
    return await get_current_state(db, user, datetime.now(timezone.utc))


@router.post("", response_model=GoalOut)
async def set_goal(
    body: GoalIn,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoalOut:
    g = await set_weekly_goal(db, user, datetime.now(timezone.utc), body)
    await db.commit()
    return g

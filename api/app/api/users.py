from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.auth import UserOut

router = APIRouter(tags=["users"])


class PaceIn(BaseModel):
    # Must stay in sync with settings.NEW_PER_DAY keys (enforced by test_pace.py).
    pace: Literal["chill", "standard", "hardcore"]


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.patch("/me/pace", response_model=UserOut)
async def set_pace(
    body: PaceIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    user.pace = body.pace
    user.onboarded = True
    await db.commit()
    return user

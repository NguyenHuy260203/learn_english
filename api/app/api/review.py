from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fsrs import State
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.catalog.groups import CARD_GROUPS
from app.models.review import Review
from app.review.budget import (
    daily_streak,
    daily_target_for,
    remaining_new_today,
    reviews_today_count,
)
from app.review.grade import grade_card
from app.review.queue import build_queue
from app.review.suspend import list_suspended, suspend_card, unsuspend_card
from app.schemas.review import (
    CountsOut,
    GradeIn,
    GradeOut,
    QueueOut,
    SuspendIn,
    SuspendedListOut,
)

router = APIRouter(prefix="/review", tags=["review"])


@router.get("/queue", response_model=QueueOut)
async def get_queue(
    book: str | None = None,
    section: UUID | None = None,
    group: str | None = None,
    limit: int | None = Query(None, ge=0),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> QueueOut:
    if group is not None and group not in CARD_GROUPS:
        raise HTTPException(status_code=422, detail="unknown group")
    return await build_queue(
        db, user, datetime.now(timezone.utc),
        book_slug=book, section_id=section, group=group, limit=limit,
    )


@router.post("/grade", response_model=GradeOut)
async def post_grade(
    body: GradeIn,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GradeOut:
    return await grade_card(
        db, user, body.card_id, body.rating, body.duration_ms,
        datetime.now(timezone.utc),
    )


@router.get("/counts", response_model=CountsOut)
async def get_counts(
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CountsOut:
    now = datetime.now(timezone.utc)
    due_now = await db.scalar(
        select(func.count()).where(
            Review.user_id == user.id, Review.due <= now, Review.suspended == False
        )
    )
    learning = await db.scalar(
        select(func.count()).where(
            Review.user_id == user.id,
            Review.state.in_((State.Learning.value, State.Relearning.value)),
            Review.suspended == False,
        )
    )
    reviews_today = await reviews_today_count(db, user.id, now)
    daily_target = daily_target_for(user.pace)
    return CountsOut(
        due_now=int(due_now or 0),
        new_remaining_today=await remaining_new_today(db, user, now),
        learning=int(learning or 0),
        reviews_today=reviews_today,
        daily_target=daily_target,
        daily_met=reviews_today >= daily_target,
        streak_days=await daily_streak(db, user.id, now),
    )


@router.post("/suspend")
async def post_suspend(
    body: SuspendIn,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await suspend_card(db, user, body.card_id, datetime.now(timezone.utc))
    return {"ok": True}


@router.post("/unsuspend")
async def post_unsuspend(
    body: SuspendIn,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await unsuspend_card(db, user, body.card_id)
    return {"ok": True}


@router.get("/suspended", response_model=SuspendedListOut)
async def get_suspended(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SuspendedListOut:
    return await list_suspended(db, user, limit=limit, offset=offset)

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.review.grade import grade_card
from app.review.queue import build_queue
from app.schemas.review import GradeIn, GradeOut, QueueOut

router = APIRouter(prefix="/review", tags=["review"])


@router.get("/queue", response_model=QueueOut)
async def get_queue(
    book: str | None = None,
    section: UUID | None = None,
    limit: int | None = Query(None, ge=0),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> QueueOut:
    return await build_queue(
        db, user, datetime.now(timezone.utc),
        book_slug=book, section_id=section, limit=limit,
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

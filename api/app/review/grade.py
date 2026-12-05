from datetime import datetime
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.item import Card
from app.models.review import Review, ReviewLog
from app.review.fsrs import (
    SCHEDULER,
    apply,
    fsrs_card_from_review,
    new_fsrs_card,
    review_fields_from_card,
)
from app.schemas.review import GradeOut


async def grade_card(
    db: AsyncSession,
    user,
    card_id: UUID,
    rating: int,
    duration_ms: int | None,
    now: datetime,
) -> GradeOut:
    if await db.get(Card, card_id) is None:
        raise HTTPException(404, "Card not found")

    review = await db.get(Review, (user.id, card_id))
    is_new = review is None
    fsrs_card = new_fsrs_card(now) if is_new else fsrs_card_from_review(review)
    card2, _log = apply(SCHEDULER, fsrs_card, rating, now)
    fields = review_fields_from_card(card2)

    reps = (review.reps if review else 0) + 1
    lapses = (review.lapses if review else 0) + (1 if rating == 1 else 0)

    if review is None:
        db.add(Review(user_id=user.id, card_id=card_id, reps=reps, lapses=lapses, **fields))
    else:
        for k, v in fields.items():
            setattr(review, k, v)
        review.reps = reps
        review.lapses = lapses

    db.add(
        ReviewLog(
            id=uuid4(), user_id=user.id, card_id=card_id, rating=rating,
            reviewed_at=now, state=fields["state"], stability=fields["stability"],
            difficulty=fields["difficulty"], duration_ms=duration_ms,
        )
    )
    await db.commit()
    return GradeOut(
        card_id=card_id, due=fields["due"], state=fields["state"],
        reps=reps, lapses=lapses, is_new_introduced=is_new,
    )

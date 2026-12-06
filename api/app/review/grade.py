from datetime import datetime
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.gamification.service import award_new_card
from app.models.item import Card
from app.models.review import Review, ReviewLog
from app.models.user import User
from app.review.budget import maybe_award_daily_bonus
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

    user_id = user.id  # capture: rollback expires the ORM user
    review = await db.get(Review, (user_id, card_id))
    if review is None:
        fsrs_card = new_fsrs_card(now)
        card2, _log = apply(SCHEDULER, fsrs_card, rating, now)
        fields = review_fields_from_card(card2)
        reps, lapses = 1, _lapse_inc(rating)
        db.add(Review(user_id=user_id, card_id=card_id, reps=reps, lapses=lapses, **fields))
        _add_log(db, user_id, card_id, rating, now, fields, duration_ms)
        try:
            # Adds a goal lookup + scope join to the new-card grade path only (new cards are
            # day-capped); accepted for v1. Inside the try: award's queries autoflush the
            # Review insert, so a concurrent-insert IntegrityError can surface here too.
            # Atomic with the Review insert (single commit).
            await award_new_card(db, user, card_id, now)
            await maybe_award_daily_bonus(db, user, now)
            await db.commit()
        except IntegrityError:
            # Concurrent first grade inserted the row already: fall back to UPDATE.
            await db.rollback()
            review = await db.get(Review, (user_id, card_id))
            if review is None:
                raise
            # I-2.1: pass user so the daily bonus is not skipped when a concurrent
            # first-grade race routes us through this fallback (bonus stays
            # once-per-day via the guard inside maybe_award_daily_bonus).
            # db.rollback() expired the ORM user, so re-fetch it by the id
            # captured before the rollback — otherwise attribute access inside
            # maybe_award_daily_bonus would trigger an implicit async refresh.
            fresh_user = await db.get(User, user_id)
            return await _grade_existing(
                db, user_id, review, card_id, rating, duration_ms, now,
                user=fresh_user if fresh_user is not None else user,
            )
        return GradeOut(
            card_id=card_id, due=fields["due"], state=fields["state"],
            reps=reps, lapses=lapses, is_new_introduced=True,
        )
    return await _grade_existing(
        db, user_id, review, card_id, rating, duration_ms, now, user=user
    )


def _lapse_inc(rating: int) -> int:
    # v1: lapses counts every Again press (rating==1); this is an analytics counter only
    # and is NOT fed back into FSRS scheduling, so it intentionally differs from
    # FSRS/Anki's Review->Relearning lapse definition.
    return 1 if rating == 1 else 0


def _add_log(db, user_id, card_id, rating, now, fields, duration_ms) -> None:
    db.add(
        ReviewLog(
            id=uuid4(), user_id=user_id, card_id=card_id, rating=rating,
            reviewed_at=now, state=fields["state"], stability=fields["stability"],
            difficulty=fields["difficulty"], duration_ms=duration_ms,
        )
    )


async def _grade_existing(
    db, user_id, review, card_id, rating, duration_ms, now, *, user=None
) -> GradeOut:
    # v1: no row lock here. A rare same-user double-submit of the SAME card can
    # under-count reps by one and write two ReviewLogs; impact is analytics-only (the
    # final FSRS state is still a valid transition). Accepted for v1 to keep the grade
    # path lock-free on the p95<50ms hot path; revisit with an idempotency key or
    # SELECT FOR UPDATE if it matters.
    card2, _log = apply(SCHEDULER, fsrs_card_from_review(review), rating, now)
    fields = review_fields_from_card(card2)
    for k, v in fields.items():
        setattr(review, k, v)
    review.reps = review.reps + 1
    review.lapses = review.lapses + _lapse_inc(rating)
    reps, lapses = review.reps, review.lapses
    _add_log(db, user_id, card_id, rating, now, fields, duration_ms)
    if user is not None:
        await maybe_award_daily_bonus(db, user, now)
    await db.commit()
    return GradeOut(
        card_id=card_id, due=fields["due"], state=fields["state"],
        reps=reps, lapses=lapses, is_new_introduced=False,
    )

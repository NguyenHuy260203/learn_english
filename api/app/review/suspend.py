"""Suspend ("Biết rồi") service: keep a card out of every future session."""
from datetime import datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.book import Book, Section
from app.models.item import Card, Item
from app.models.review import Review
from app.review.fsrs import SCHEDULER, apply, new_fsrs_card, review_fields_from_card
from app.schemas.review import SuspendedCardOut, SuspendedListOut


async def suspend_card(
    db: AsyncSession, user, card_id: UUID, now: datetime
) -> None:
    """Mark a card as known.

    Creates the Review row on first suspend with FSRS state equivalent to "a
    brand-new card graded Good" (no ReviewLog, no points — a suspend is not a
    graded review), then sets suspended=True.
    """
    if await db.get(Card, card_id) is None:
        raise HTTPException(404, "Card not found")

    user_id = user.id  # capture: rollback expires the ORM user
    review = await db.get(Review, (user_id, card_id))
    if review is None:
        fsrs_card = new_fsrs_card(now)
        card2, _log = apply(SCHEDULER, fsrs_card, 3, now)
        fields = review_fields_from_card(card2)
        review = Review(user_id=user_id, card_id=card_id, suspended=True, **fields)
        db.add(review)
    else:
        review.suspended = True
    await db.commit()


async def unsuspend_card(db: AsyncSession, user, card_id: UUID) -> None:
    if await db.get(Card, card_id) is None:
        raise HTTPException(404, "Card not found")

    user_id = user.id
    review = await db.get(Review, (user_id, card_id))
    if review is not None:
        review.suspended = False
    await db.commit()


async def list_suspended(
    db: AsyncSession, user, *, limit: int, offset: int
) -> SuspendedListOut:
    total = int(
        await db.scalar(
            select(func.count())
            .select_from(Review)
            .where(Review.user_id == user.id, Review.suspended == True)  # noqa: E712
        )
        or 0
    )
    rows = (
        await db.execute(
            select(Card, Item, Book, Section, Review.last_reviewed)
            .join(Item, Card.item_id == Item.id)
            .join(Section, Item.section_id == Section.id)
            .join(Book, Section.book_id == Book.id)
            .join(Review, (Review.card_id == Card.id) & (Review.user_id == user.id))
            .where(Review.suspended == True)  # noqa: E712
            .order_by(Review.last_reviewed.desc().nulls_last(), Card.id)
            .limit(limit)
            .offset(offset)
        )
    ).all()
    items = [
        SuspendedCardOut(
            card_id=c.id,
            term=i.term,
            template=c.template,
            book_slug=b.slug,
            book_title=b.title,
            section_label=sec.label,
            suspended_at=last_reviewed,
        )
        for c, i, b, sec, last_reviewed in rows
    ]
    return SuspendedListOut(items=items, total=total, limit=limit, offset=offset)

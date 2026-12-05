from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.book import Book, Section
from app.models.item import Card, Item
from app.models.review import Review
from app.review.budget import remaining_new_today
from app.schemas.review import QueueCard, QueueOut


def _to_card(
    card: Card, item: Item, book: Book, *, is_new: bool, due: datetime | None
) -> QueueCard:
    return QueueCard(
        card_id=card.id,
        item_id=item.id,
        track=book.track,
        template=card.template,
        kind=item.kind,
        term=item.term,
        is_new=is_new,
        due=due,
        payload=item.payload,
    )


async def build_queue(
    db: AsyncSession,
    user,
    now: datetime,
    *,
    book_slug: str | None = None,
    section_id: UUID | None = None,
    limit: int | None = None,
) -> QueueOut:
    # new_remaining is the budget at queue-open, BEFORE the new cards served here
    # are graded: a card only counts as "introduced" on its first grade (Task 4).
    budget = await remaining_new_today(db, user, now)

    def scoped(stmt):
        if book_slug is not None:
            stmt = stmt.where(Book.slug == book_slug)
        if section_id is not None:
            stmt = stmt.where(Section.id == section_id)
        return stmt

    base = (
        sa.select(Card, Item, Book)
        .join(Item, Card.item_id == Item.id)
        .join(Section, Item.section_id == Section.id)
        .join(Book, Section.book_id == Book.id)
    )

    # Due: any FSRS state, soonest first (scope filters apply here too).
    due_filter = sa.and_(Review.card_id == Card.id, Review.user_id == user.id)
    count_stmt = scoped(
        sa.select(sa.func.count())
        .select_from(Card)
        .join(Item, Card.item_id == Item.id)
        .join(Section, Item.section_id == Section.id)
        .join(Book, Section.book_id == Book.id)
        .join(Review, due_filter)
        .where(Review.due <= now)
    )
    due_count = int(await db.scalar(count_stmt) or 0)

    due_stmt = scoped(
        base.add_columns(Review.due)
        .join(Review, due_filter)
        .where(Review.due <= now)
        .order_by(Review.due, Card.id)
    )
    # limit=None loads every due row (unbounded); acceptable for now.
    if limit is not None:
        due_stmt = due_stmt.limit(limit)
    due_rows = (await db.execute(due_stmt)).all()
    due_cards = [
        _to_card(c, i, b, is_new=False, due=d) for c, i, b, d in due_rows
    ]

    # New: cards this user has no Review row for, in curriculum order.
    new_cards: list[QueueCard] = []
    if budget > 0:
        new_stmt = scoped(
            base.where(
                ~sa.exists().where(
                    Review.card_id == Card.id, Review.user_id == user.id
                )
            )
            .order_by(Book.order, Section.order, Item.order, Card.order, Card.id)
            .limit(budget)
        )
        new_rows = (await db.execute(new_stmt)).all()
        new_cards = [_to_card(c, i, b, is_new=True, due=None) for c, i, b in new_rows]

    cards = due_cards + new_cards
    if limit is not None:
        cards = cards[: max(0, limit)]
    return QueueOut(cards=cards, due_count=due_count, new_remaining=budget)

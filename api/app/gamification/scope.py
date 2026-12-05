from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Card, Item


async def card_in_scope(
    db: AsyncSession, card_id: UUID, scope_type: str, scope_ref: dict
) -> bool:
    """True iff the card falls within the weekly-goal scope."""
    if scope_type == "cardset":
        return str(card_id) in scope_ref["card_ids"]
    if scope_type == "book":
        column, wanted = Item.book_id, UUID(scope_ref["book_id"])
    elif scope_type == "section":
        column, wanted = Item.section_id, UUID(scope_ref["section_id"])
    else:
        raise ValueError(f"unknown scope_type: {scope_type!r}")

    actual = (
        await db.execute(
            sa.select(column).join(Card, Card.item_id == Item.id).where(Card.id == card_id)
        )
    ).scalar_one_or_none()
    return actual == wanted

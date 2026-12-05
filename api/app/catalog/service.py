from collections import defaultdict
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.book import Book, Section
from app.models.item import Card, Item
from app.models.review import Review
from app.schemas.catalog import BookNode, CatalogOut, SectionNode, TrackNode


async def build_catalog(db: AsyncSession, user, now: datetime) -> CatalogOut:
    """Track -> Book -> Section tree with this user's due/new card counts.

    due = card has a Review with due <= now; new = card has no Review (unseen
    pool, not capped by the daily budget); future-due cards count as neither.
    """
    # Sections with no cards still appear (counts 0): start from Section/Book.
    sections_q = (
        sa.select(Section, Book)
        .join(Book, Section.book_id == Book.id)
        .order_by(Book.order, Book.slug, Section.order)
    )
    cards_q = (
        sa.select(Item.section_id, Review.due)
        .select_from(Card)
        .join(Item, Card.item_id == Item.id)
        .join(Section, Item.section_id == Section.id)
        .join(Book, Section.book_id == Book.id)
        .outerjoin(Review, sa.and_(Review.card_id == Card.id, Review.user_id == user.id))
    )

    due: dict = defaultdict(int)
    new: dict = defaultdict(int)
    for section_id, review_due in (await db.execute(cards_q)).all():
        if review_due is None:
            new[section_id] += 1
        elif review_due <= now:
            due[section_id] += 1

    books: dict = {}
    tracks: dict[str, list[BookNode]] = {}
    for section, book in (await db.execute(sections_q)).all():
        node = books.get(book.id)
        if node is None:
            node = BookNode(
                slug=book.slug, title=book.title, track=book.track,
                grouping_label=book.grouping_label, order=book.order,
                due_count=0, new_count=0, sections=[],
            )
            books[book.id] = node
            tracks.setdefault(book.track, []).append(node)
        sec = SectionNode(
            id=section.id, order=section.order, label=section.label,
            title=section.title, due_count=due[section.id], new_count=new[section.id],
        )
        node.sections.append(sec)
        node.due_count += sec.due_count
        node.new_count += sec.new_count

    return CatalogOut(tracks=[TrackNode(track=t, books=b) for t, b in tracks.items()])

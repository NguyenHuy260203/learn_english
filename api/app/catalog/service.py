from collections import defaultdict
from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.groups import group_of
from app.models.book import Book, Section
from app.models.item import Card, Item
from app.models.review import Review
from app.schemas.catalog import (
    BookNode,
    CatalogOut,
    GroupCounts,
    SectionCardNode,
    SectionItemNode,
    SectionItemsOut,
    SectionNode,
    TrackNode,
)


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
        sa.select(Item.section_id, Card.template, Review.due, Review.suspended)
        .select_from(Card)
        .join(Item, Card.item_id == Item.id)
        .outerjoin(Review, sa.and_(Review.card_id == Card.id, Review.user_id == user.id))
    )

    due: dict = defaultdict(int)
    new: dict = defaultdict(int)
    total: dict = defaultdict(int)
    done: dict = defaultdict(int)
    # Per-group breakdown, keyed by (section_id, group_name). Only groups with
    # at least one (non-suspended) card get an entry. Unknown templates
    # (group_of -> None) count toward no group.
    g_total: dict = defaultdict(int)
    g_done: dict = defaultdict(int)
    g_due: dict = defaultdict(int)
    g_new: dict = defaultdict(int)
    for section_id, template, review_due, suspended in (
        await db.execute(cards_q)
    ).all():
        group = group_of(template)
        if review_due is None:
            # No Review row: unseen -> counts toward total, not done.
            new[section_id] += 1
            total[section_id] += 1
            if group is not None:
                g_new[(section_id, group)] += 1
                g_total[(section_id, group)] += 1
            continue
        if suspended:
            # Suspended cards are excluded from ALL progress counters
            # (total/done/due) so they never block unit completion: a unit is
            # completed when every NON-suspended card has a Review.
            continue
        done[section_id] += 1
        total[section_id] += 1
        if review_due <= now:
            due[section_id] += 1
        if group is not None:
            g_done[(section_id, group)] += 1
            g_total[(section_id, group)] += 1
            if review_due <= now:
                g_due[(section_id, group)] += 1

    books: dict = {}
    tracks: dict[str, list[BookNode]] = {}
    for section, book in (await db.execute(sections_q)).all():
        node = books.get(book.id)
        if node is None:
            node = BookNode(
                id=book.id, slug=book.slug, title=book.title, track=book.track,
                grouping_label=book.grouping_label, order=book.order,
                due_count=0, new_count=0, total_cards=0, done_cards=0, sections=[],
            )
            books[book.id] = node
            tracks.setdefault(book.track, []).append(node)
        groups = {
            group: GroupCounts(
                total_cards=g_total[(section.id, group)],
                done_cards=g_done[(section.id, group)],
                due_count=g_due[(section.id, group)],
                new_count=g_new[(section.id, group)],
            )
            for group in {g for (sid, g) in g_total if sid == section.id}
        }
        sec = SectionNode(
            id=section.id, order=section.order, label=section.label,
            title=section.title, due_count=due.get(section.id, 0),
            new_count=new.get(section.id, 0), total_cards=total.get(section.id, 0),
            done_cards=done.get(section.id, 0), groups=groups,
        )
        node.sections.append(sec)
        node.due_count += sec.due_count
        node.new_count += sec.new_count
        node.total_cards += sec.total_cards
        node.done_cards += sec.done_cards
        for group, gc in groups.items():
            bg = node.groups.get(group)
            if bg is None:
                node.groups[group] = gc.model_copy()
            else:
                bg.total_cards += gc.total_cards
                bg.done_cards += gc.done_cards
                bg.due_count += gc.due_count
                bg.new_count += gc.new_count

    return CatalogOut(tracks=[TrackNode(track=t, books=b) for t, b in tracks.items()])


async def list_section_items(
    db: AsyncSession, user, section_id: UUID
) -> SectionItemsOut:
    """Items -> cards in a Section with this user's per-card `is_new`.

    is_new = this user has no Review row for the card (same as catalog "new").
    Ordered by Item.order then Card.order. Unknown section -> empty list.
    """
    rows_q = (
        sa.select(
            Item.id, Item.order, Item.kind, Item.term,
            Card.id, Card.template, Card.order, Review.card_id,
        )
        .select_from(Item)
        .join(Card, Card.item_id == Item.id)
        .outerjoin(Review, sa.and_(Review.card_id == Card.id, Review.user_id == user.id))
        .where(Item.section_id == section_id)
        .order_by(Item.order, Card.order)
    )

    items: dict = {}
    order: list = []
    for item_id, item_order, kind, term, card_id, template, card_order, reviewed in (
        await db.execute(rows_q)
    ).all():
        node = items.get(item_id)
        if node is None:
            node = SectionItemNode(
                item_id=item_id, order=item_order, kind=kind, term=term, cards=[]
            )
            items[item_id] = node
            order.append(item_id)
        node.cards.append(
            SectionCardNode(
                card_id=card_id, template=template, order=card_order,
                is_new=reviewed is None,
            )
        )

    return SectionItemsOut(section_id=section_id, items=[items[i] for i in order])

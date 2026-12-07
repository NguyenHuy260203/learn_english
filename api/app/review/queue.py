from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.groups import CARD_GROUPS
from app.models.book import Book, Section
from app.models.item import Card, Item
from app.models.review import Review
from app.review.budget import remaining_new_today
from app.schemas.review import QueueCard, QueueOut

# Server-side safety cap so an omitted client limit can't return an unbounded backlog.
DEFAULT_DUE_CAP = 200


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
    group: str | None = None,
    limit: int | None = None,
) -> QueueOut:
    # new_remaining is the budget at queue-open (kept for display only — pace is
    # a daily target now and no longer caps the new cards served here: a card
    # only counts as "introduced" on its first grade).
    budget = await remaining_new_today(db, user, now)

    def scoped(stmt):
        if book_slug is not None:
            stmt = stmt.where(Book.slug == book_slug)
        if section_id is not None:
            stmt = stmt.where(Section.id == section_id)
        if group is not None:
            stmt = stmt.where(Card.template.in_(CARD_GROUPS[group]))
        return stmt

    base = (
        sa.select(Card, Item, Book)
        .join(Item, Card.item_id == Item.id)
        .join(Section, Item.section_id == Section.id)
        .join(Book, Section.book_id == Book.id)
    )

    # Due: any FSRS state, soonest first (scope filters apply here too).
    # Suspended ("Biết rồi") cards never come back as due.
    due_filter = sa.and_(
        Review.card_id == Card.id, Review.user_id == user.id, Review.suspended == False
    )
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

    # Group-scoped due pick. With a group filter: one card per item within that
    # group (the earliest-due sibling wins) — the old rule. Without a filter:
    # one card per (item, group) so a multi-group item with both cards due
    # serves one per group (owner-approved: no-group returns all templates),
    # symmetric with the group-aware new_pick below. A single-group item keeps
    # the one-card-per-item rule either way.
    group_pick = (
        sa.literal(group) if group is not None
        else sa.case(
            *[
                (Card.template.in_(templates), sa.literal(name))
                for name, templates in CARD_GROUPS.items()
            ],
            else_=sa.literal(""),
        )
    )
    due_rank = sa.func.row_number().over(
        partition_by=[Card.item_id, group_pick],
        order_by=[Review.due, Card.id],
    ).label("_rn")
    due_ranked = scoped(
        sa.select(Card.id, due_rank)
        .join(Item, Card.item_id == Item.id)
        .join(Section, Item.section_id == Section.id)
        .join(Book, Section.book_id == Book.id)
        .join(Review, due_filter)
        .where(Review.due <= now)
    ).subquery()
    due_pick = sa.select(due_ranked.c.id).where(due_ranked.c._rn == 1)
    due_stmt = (
        base.add_columns(Review.due)
        .join(Review, due_filter)
        .where(Card.id.in_(due_pick))
        .order_by(Review.due, Card.id)
    )
    # Always bounded: the client limit, else the server default cap. due_count above
    # stays the true uncapped total so the client still learns the backlog size.
    effective_due_cap = limit if limit is not None else DEFAULT_DUE_CAP
    due_stmt = due_stmt.limit(effective_due_cap)
    due_rows = (await db.execute(due_stmt)).all()
    due_cards = [
        _to_card(c, i, b, is_new=False, due=d) for c, i, b, d in due_rows
    ]

    # New: cards this user has no Review row for, in curriculum order.
    # Pace is a daily TARGET, not a cap (Study UX v2): new cards fill whatever
    # room the page has left after due cards regardless of remaining budget —
    # skip the query entirely when there is none (due filled the page, or limit=0).
    new_room = max(0, effective_due_cap - len(due_cards))
    new_take = new_room
    new_cards: list[QueueCard] = []
    if new_take > 0:
        # An item with a due sibling is already represented by that due card; among
        # an item's new cards keep only the lowest Card.order. A suspended sibling
        # is not "due", so its item's other cards may surface as new.
        sib = sa.orm.aliased(Card)
        # SQL-side template→group mapping (group_of is Python-only, unusable on
        # a column expression). With a group filter, this is simply the filter's
        # literal value. Without one, unknown templates share the "" partition:
        # an item mixing known and unknown templates then behaves as if the
        # unknown cards formed their own separate "group" — the row_number dedup
        # below keeps one known-template card AND one unknown-template card per
        # item, instead of the old rule dropping one of them arbitrarily.
        group_partition = (
            sa.literal(group) if group is not None
            else sa.case(
                *[
                    (Card.template.in_(templates), sa.literal(name))
                    for name, templates in CARD_GROUPS.items()
                ],
                else_=sa.literal(""),
            )
        )
        # Group-scoped sibling suppression: the due sibling's template is mapped
        # to its group (same CASE as above, on the aliased sibling) and it only
        # suppresses when that group equals the candidate card's group — the two
        # study parts are independent, so a due term_def must NOT hide a
        # sent_en_vi card from a ?group=sentence session (and vice versa).
        sib_group = sa.case(
            *[
                (sib.template.in_(templates), sa.literal(name))
                for name, templates in CARD_GROUPS.items()
            ],
            else_=sa.literal(""),
        )
        due_sibling = (
            sa.exists()
            .where(sib.item_id == Card.item_id)
            .where(
                Review.card_id == sib.id,
                Review.user_id == user.id,
                Review.due <= now,
                Review.suspended == False,
                sib_group == group_partition,
            )
        )
        # Sibling dedup, group-aware:
        # - group filter set (or single-group item): one card per item, the
        #   lowest Card.order wins (row_number == 1) — preserves the old rule;
        # - multi-group item without a group filter: serve every template
        #   (owner-approved: no-group returns all templates).
        rn = sa.func.row_number().over(
            partition_by=[Card.item_id, group_partition],
            order_by=[Card.order, Card.id],
        ).label("_rn")
        # count(DISTINCT) OVER() is unsupported in PG; min != max over the item
        # partition means the item's new cards span more than one group.
        gmin = sa.func.min(group_partition).over(partition_by=Card.item_id).label("_gmin")
        gmax = sa.func.max(group_partition).over(partition_by=Card.item_id).label("_gmax")
        ranked = scoped(
            sa.select(Card.id, rn, gmin, gmax)
            .join(Item, Card.item_id == Item.id)
            .join(Section, Item.section_id == Section.id)
            .join(Book, Section.book_id == Book.id)
            .where(
                ~sa.exists().where(
                    Review.card_id == Card.id, Review.user_id == user.id
                ),
                ~due_sibling,
            )
        ).subquery()
        new_pick = sa.select(ranked.c.id).where(
            sa.or_(ranked.c._gmin != ranked.c._gmax, ranked.c._rn == 1)
        )
        new_stmt = (
            base.where(Card.id.in_(new_pick))
            .order_by(Book.order, Section.order, Item.order, Card.order, Card.id)
            .limit(new_take)
        )
        new_rows = (await db.execute(new_stmt)).all()
        new_cards = [_to_card(c, i, b, is_new=True, due=None) for c, i, b in new_rows]

    cards = due_cards + new_cards
    if limit is not None:
        cards = cards[: max(0, limit)]
    return QueueOut(cards=cards, due_count=due_count, new_remaining=budget)

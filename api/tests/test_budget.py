import uuid
from datetime import datetime, timedelta, timezone

from app.config import settings
from app.models.book import Book, Section
from app.models.item import Card, Item
from app.models.review import ReviewLog
from app.models.user import User
from app.review.clock import day_window_utc
from app.review.budget import new_introduced_today, remaining_new_today

TZ = "Asia/Ho_Chi_Minh"
UTC = timezone.utc
# 2026-03-15 12:00 local (05:00Z); today window = 03-14T17:00Z .. 03-15T17:00Z
NOW = datetime(2026, 3, 15, 5, 0, tzinfo=UTC)
TODAY_EARLY = datetime(2026, 3, 14, 17, 30, tzinfo=UTC)  # 00:30 local today
TODAY_LATE = datetime(2026, 3, 15, 3, 0, tzinfo=UTC)
YESTERDAY = NOW - timedelta(hours=26)


async def _seed(db, n_cards, pace="standard"):
    user = User(id=uuid.uuid4(), email=f"{uuid.uuid4()}@x.io", password_hash="x", pace=pace)
    book = Book(
        id=uuid.uuid4(), slug=f"b-{uuid.uuid4()}", title="B", track="collocation",
        grouping_label="Unit", importer="x", source_file="x",
    )
    sec = Section(id=uuid.uuid4(), book_id=book.id, order=1, label="Unit 1", title="U")
    db.add_all([user, book, sec])
    await db.flush()
    cards = []
    for i in range(n_cards):
        item = Item(
            id=uuid.uuid4(), book_id=book.id, section_id=sec.id, order=i,
            kind="word", term=f"t{i}", payload={},
        )
        db.add(item)
        await db.flush()
        card = Card(id=uuid.uuid4(), item_id=item.id, template="term", order=0)
        db.add(card)
        cards.append(card)
    await db.flush()
    return user, cards


def _log(user, card, at):
    return ReviewLog(id=uuid.uuid4(), user_id=user.id, card_id=card.id, rating=3, reviewed_at=at)


async def test_new_introduced_today_counts_first_reviews_only(db_session):
    user, (a, b, c, d) = await _seed(db_session, 4)
    db_session.add_all([
        _log(user, a, YESTERDAY),
        _log(user, b, TODAY_EARLY),
        _log(user, c, TODAY_EARLY),
        _log(user, c, TODAY_LATE),
        _log(user, d, YESTERDAY),
        _log(user, d, TODAY_LATE),
    ])
    await db_session.flush()
    assert await new_introduced_today(db_session, user.id, NOW, TZ) == 2


async def test_other_users_not_counted(db_session):
    user, (a,) = await _seed(db_session, 1)
    other, _ = await _seed(db_session, 0)
    db_session.add(_log(user, a, TODAY_LATE))
    await db_session.flush()
    assert await new_introduced_today(db_session, other.id, NOW, TZ) == 0
    assert await new_introduced_today(db_session, user.id, NOW, TZ) == 1


async def test_remaining_new_today(db_session):
    user, cards = await _seed(db_session, 2)
    db_session.add_all([_log(user, cards[0], TODAY_LATE), _log(user, cards[1], TODAY_LATE)])
    await db_session.flush()
    assert settings.NEW_PER_DAY["standard"] == 10
    assert await remaining_new_today(db_session, user, NOW) == 8


async def test_remaining_floors_at_zero(db_session):
    user, cards = await _seed(db_session, 12)
    db_session.add_all([_log(user, c, TODAY_LATE) for c in cards])
    await db_session.flush()
    assert await new_introduced_today(db_session, user.id, NOW, TZ) == 12
    assert await remaining_new_today(db_session, user, NOW) == 0


async def test_window_boundaries_start_inclusive_end_exclusive(db_session):
    user, (at_start, at_end, just_before_end) = await _seed(db_session, 3)
    start, end = day_window_utc(NOW, TZ)
    db_session.add_all([
        _log(user, at_start, start),
        _log(user, at_end, end),
        _log(user, just_before_end, end - timedelta(microseconds=1)),
    ])
    await db_session.flush()
    # start and just-before-end count; exactly-end belongs to tomorrow
    assert await new_introduced_today(db_session, user.id, NOW, TZ) == 2

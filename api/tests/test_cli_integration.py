"""Full-data integration: import-all against the real pdf_vocabulary/ files."""
from pathlib import Path

from sqlalchemy import func, select

from app.cli import run_import_all
from app.models import Book, Card, Dictionary, Item, Section

VOCAB_DIR = str(Path(__file__).resolve().parents[2] / "pdf_vocabulary")


async def _count(session, model, *where):
    return await session.scalar(select(func.count()).select_from(model).where(*where))


async def _snapshot(session) -> dict:
    snap = {"books": await _count(session, Book), "dictionary": await _count(session, Dictionary)}
    for slug in ("vocab-merged", "common-phrases"):
        bid = await session.scalar(select(Book.id).where(Book.slug == slug))
        assert bid is not None, slug
        snap[slug] = {
            "sections": await _count(session, Section, Section.book_id == bid),
            "items": await _count(session, Item, Item.book_id == bid),
            "cards": await _count(
                session, Card, Card.item_id.in_(select(Item.id).where(Item.book_id == bid))
            ),
            "orders": sorted(
                (await session.scalars(select(Section.order).where(Section.book_id == bid))).all()
            ),
        }
    return snap


async def test_import_all_counts(db_session):
    summary = await run_import_all(db_session, VOCAB_DIR)
    assert summary["dictionary"] == 1940

    snap = await _snapshot(db_session)
    assert snap["books"] == 2
    assert snap["dictionary"] == 1940
    v, p = snap["vocab-merged"], snap["common-phrases"]
    assert (v["sections"], v["items"], v["cards"]) == (25, 1974, 5922)  # 3 cards/item: term_def, cloze, sent_en_vi
    assert (p["sections"], p["items"], p["cards"]) == (43, 857, 1714)

    # Section.order is independent per book (no collision / renumbering).
    assert v["orders"][0] == 1 and p["orders"][0] == 1
    assert len(set(v["orders"])) == 25 and len(set(p["orders"])) == 43

    # CLI-level idempotency: second pass changes nothing.
    await run_import_all(db_session, VOCAB_DIR)
    assert await _snapshot(db_session) == snap

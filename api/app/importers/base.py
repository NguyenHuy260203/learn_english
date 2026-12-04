"""Importer framework: parsed types + idempotent UPSERT loader.

SURVIVAL-CRITICAL: load() only INSERTs or UPDATEs, it NEVER deletes. Deleting a
Card would cascade-delete its Review rows (learner FSRS history). Rows that
disappear from a re-imported source are therefore left in place (stale) in v1.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.ids import book_id, card_id, item_id, section_id
from app.models import Book, Card, Item, Section


@dataclass
class ParsedCard:
    template: str
    order: int


@dataclass
class ParsedItem:
    index: int
    kind: str
    term: str
    payload: dict
    cards: list[ParsedCard] = field(default_factory=list)


@dataclass
class ParsedSection:
    order: int
    label: str
    title: str
    items: list[ParsedItem] = field(default_factory=list)


@dataclass
class ParsedBook:
    slug: str
    title: str
    track: str
    grouping_label: str | None
    importer: str
    source_file: str
    order: int
    sections: list[ParsedSection] = field(default_factory=list)


@dataclass(frozen=True)
class ImportStats:
    sections: int
    items: int
    cards: int


class Importer(Protocol):
    slug: str

    def parse(self, path: str) -> ParsedBook: ...


async def _upsert(session: AsyncSession, model, values: dict, mutable: list[str]) -> None:
    stmt = insert(model).values(**values)
    stmt = stmt.on_conflict_do_update(
        index_elements=[model.id], set_={c: stmt.excluded[c] for c in mutable}
    )
    await session.execute(stmt)


async def load(
    session: AsyncSession, parsed: ParsedBook, *, flags: list[dict] | None = None
) -> ImportStats:
    """UPSERT a ParsedBook by deterministic ids. Never deletes.

    `flags` ("needs manual review" dicts) are accepted but IGNORED in v1; the
    importer/CLI is expected to report them.
    """
    if "|" in parsed.slug:
        raise ValueError(f"slug must not contain '|': {parsed.slug!r}")

    bid = book_id(parsed.slug)
    await _upsert(
        session, Book,
        dict(id=bid, slug=parsed.slug, title=parsed.title, track=parsed.track,
             grouping_label=parsed.grouping_label, importer=parsed.importer,
             source_file=parsed.source_file, order=parsed.order),
        ["title", "track", "grouping_label", "importer", "source_file", "order"],
    )

    n_sections = n_items = n_cards = 0
    for sec in parsed.sections:
        sid = section_id(parsed.slug, sec.order)
        await _upsert(
            session, Section,
            dict(id=sid, book_id=bid, order=sec.order, label=sec.label, title=sec.title),
            ["label", "title"],
        )
        n_sections += 1
        for it in sec.items:
            iid = item_id(parsed.slug, sec.order, it.index)
            await _upsert(
                session, Item,
                dict(id=iid, book_id=bid, section_id=sid, order=it.index,
                     kind=it.kind, term=it.term, payload=it.payload),
                ["kind", "term", "payload"],
            )
            n_items += 1
            for c in it.cards:
                await _upsert(
                    session, Card,
                    dict(id=card_id(iid, c.template), item_id=iid,
                         template=c.template, order=c.order),
                    ["template", "order"],
                )
                n_cards += 1

    return ImportStats(sections=n_sections, items=n_items, cards=n_cards)

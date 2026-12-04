"""Deterministic UUIDv5 identifiers for books, sections, items and cards.

Natural keys are POSITIONAL (slug, section order, item index, template), never
mutable text such as a term. Re-importing a book therefore yields the same ids,
which keeps FSRS review history attached to the same card_id.

NAMESPACE is frozen. Changing it would re-key every row in the database.
"""

import uuid

NAMESPACE: uuid.UUID = uuid.UUID("de90bbfd-7f7d-446c-b7bc-9762a0b9cea6")


def _uuid(*parts: object) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, "|".join(str(p) for p in parts))


def book_id(slug: str) -> uuid.UUID:
    return _uuid(slug)


def section_id(slug: str, section_order: int) -> uuid.UUID:
    return _uuid(slug, section_order)


def item_id(slug: str, section_order: int, item_index: int) -> uuid.UUID:
    return _uuid(slug, section_order, item_index)


def card_id(item_id: uuid.UUID, template: str) -> uuid.UUID:
    return _uuid(str(item_id), template)

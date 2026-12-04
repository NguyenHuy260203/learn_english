"""Loader for pdf_vocabulary/oxford_dictionary.json (reference data, not a book).

Not a ParsedBook importer and not in REGISTRY: the dictionary is lookup data for
the "click a word" popover. Re-load is an idempotent UPSERT keyed by the
lowercased QUERIED WORD (the entries-dict key), NOT the Oxford `headword` field.
Keying on `headword` (a lemma) collapses inflections such as "acquired" and
"acquire" into one row. `_meta.not_found` is ignored (those words have no entry).
"""
from __future__ import annotations

import json

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Dictionary


async def load_dictionary(session: AsyncSession, path: str) -> int:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    count = 0
    for key, entry in data["entries"].items():
        # Key on the queried form (the dict key), not the Oxford lemma `headword`:
        # keying on headword collapses inflections (e.g. "acquired" -> "acquire").
        values = dict(
            word=key.lower(),
            pos=entry.get("pos"),
            ipa_uk=entry.get("ipa_uk"),
            ipa_us=entry.get("ipa_us"),
            audio_uk=entry.get("audio_uk"),
            audio_us=entry.get("audio_us"),
            definitions=entry.get("definitions"),
            url=entry.get("url"),
        )
        stmt = insert(Dictionary).values(**values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[Dictionary.word],
            set_={c: stmt.excluded[c] for c in values if c != "word"},
        )
        await session.execute(stmt)
        count += 1
    return count

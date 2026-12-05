"""Dictionary lookup: exact match first, then lemma, else not-found."""

import re
import urllib.parse

from sqlalchemy.ext.asyncio import AsyncSession

from app.dictionary.lemma import lemmatize
from app.models import Dictionary
from app.schemas.dictionary import DictEntry, LookupOut

OXFORD_BASE = "https://www.oxfordlearnersdictionaries.com/definition/english/"

# Leading/trailing runs of anything that is not a letter or digit (unicode-aware).
_EDGE_JUNK = re.compile(r"^[\W_]+|[\W_]+$")


def normalize_query(raw: str) -> str:
    """Lowercase, trim, strip edge punctuation; keep internal ' - and spaces."""
    return _EDGE_JUNK.sub("", raw.strip().lower())


def fallback_url(word: str) -> str:
    return OXFORD_BASE + urllib.parse.quote(word, safe="")


def _to_entry(row: Dictionary) -> DictEntry:
    return DictEntry(
        word=row.word,
        pos=row.pos,
        ipa_uk=row.ipa_uk,
        ipa_us=row.ipa_us,
        audio_uk=row.audio_uk,
        audio_us=row.audio_us,
        definitions=row.definitions,
        url=row.url,
    )


async def lookup_word(db: AsyncSession, raw: str) -> LookupOut:
    q = normalize_query(raw)
    if not q:
        return LookupOut(
            found=False, query="", matched_via="none", entry=None,
            fallback_url=fallback_url(q),
        )

    row = await db.get(Dictionary, q)
    if row is not None:
        return LookupOut(
            found=True, query=q, matched_via="exact", entry=_to_entry(row),
            fallback_url=fallback_url(q),
        )

    lemma = lemmatize(q)
    if lemma != q:
        row = await db.get(Dictionary, lemma)
        if row is not None:
            return LookupOut(
                found=True, query=q, matched_via="lemma", entry=_to_entry(row),
                fallback_url=fallback_url(q),
            )

    return LookupOut(
        found=False, query=q, matched_via="none", entry=None,
        fallback_url=fallback_url(q),
    )

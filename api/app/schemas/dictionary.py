from typing import Literal

from pydantic import BaseModel


class DictEntry(BaseModel):
    word: str
    pos: str | None = None
    ipa_uk: str | None = None
    ipa_us: str | None = None
    audio_uk: str | None = None
    audio_us: str | None = None
    definitions: list | dict | None = None
    url: str | None = None


class LookupOut(BaseModel):
    found: bool
    query: str
    matched_via: Literal["exact", "lemma", "none"]
    entry: DictEntry | None = None
    fallback_url: str

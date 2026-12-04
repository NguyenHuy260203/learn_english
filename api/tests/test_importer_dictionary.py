from pathlib import Path

import pytest
import sqlalchemy as sa

from app.models import Dictionary

SRC = str(Path(__file__).resolve().parents[2] / "pdf_vocabulary" / "oxford_dictionary.json")


async def _load(session):
    from app.importers.dictionary_oxford import load_dictionary

    return await load_dictionary(session, SRC)


@pytest.mark.asyncio
async def test_entry_count(db_session):
    count = await _load(db_session)
    assert count == 1940
    db_rows = await db_session.scalar(sa.select(sa.func.count()).select_from(Dictionary))
    assert db_rows == 1940


@pytest.mark.asyncio
async def test_reimport_is_idempotent(db_session):
    await _load(db_session)
    await _load(db_session)
    db_rows = await db_session.scalar(sa.select(sa.func.count()).select_from(Dictionary))
    assert db_rows == 1940


@pytest.mark.asyncio
async def test_lookup_is_lowercased(db_session):
    await _load(db_session)
    row = await db_session.get(Dictionary, "cv")
    assert row is not None
    assert row.word == "cv"


@pytest.mark.asyncio
async def test_not_found_ignored(db_session):
    await _load(db_session)
    assert await db_session.get(Dictionary, "vi") is None


@pytest.mark.asyncio
async def test_entry_fields(db_session):
    await _load(db_session)
    row = await db_session.get(Dictionary, "cv")
    assert isinstance(row.definitions, list) and len(row.definitions) > 0
    assert row.audio_uk and row.audio_uk.startswith("https://")

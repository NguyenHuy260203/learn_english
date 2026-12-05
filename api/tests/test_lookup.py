import pytest
from app.models import Dictionary
from app.dictionary.lemma import lemmatize
from app.dictionary.lookup import OXFORD_BASE, lookup_word, normalize_query, fallback_url


async def _seed(db, word, **kw):
    db.add(Dictionary(word=word, definitions=kw.get("definitions", ["d"]),
                      pos=kw.get("pos"), url=kw.get("url")))
    await db.flush()


@pytest.mark.asyncio
async def test_exact_hit(db_session):
    await _seed(db_session, "abandon", pos="verb")
    out = await lookup_word(db_session, "abandon")
    assert out.found and out.matched_via == "exact" and out.entry.word == "abandon"


@pytest.mark.asyncio
async def test_lemma_hit(db_session):
    await _seed(db_session, "run")
    out = await lookup_word(db_session, "running")
    assert out.found and out.matched_via == "lemma" and out.entry.word == "run"


@pytest.mark.asyncio
async def test_exact_wins_over_lemma(db_session):
    # simplemma maps "worse" -> "wrong"; both rows exist, exact must win.
    assert lemmatize("worse") != "worse"
    await _seed(db_session, "worse", pos="adjective", definitions=["comparative of bad"])
    await _seed(db_session, "wrong", pos="adjective", definitions=["incorrect"])
    out = await lookup_word(db_session, "worse")
    assert out.found and out.matched_via == "exact"
    assert out.entry.word == "worse"


@pytest.mark.asyncio
async def test_lemma_absent_returns_not_found(db_session):
    assert lemmatize("runnings") != "runnings"
    out = await lookup_word(db_session, "runnings")
    assert out.found is False and out.matched_via == "none" and out.entry is None


def _count_gets(db_session, monkeypatch):
    calls = []
    orig = db_session.get

    async def wrapped(*a, **kw):
        calls.append(a)
        return await orig(*a, **kw)

    monkeypatch.setattr(db_session, "get", wrapped)
    return calls


@pytest.mark.asyncio
async def test_lemma_query_skipped_when_lemma_equals_query(db_session, monkeypatch):
    assert lemmatize("zzzznotaword") == "zzzznotaword"
    calls = _count_gets(db_session, monkeypatch)
    out = await lookup_word(db_session, "zzzznotaword")
    assert out.found is False
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_lemma_query_runs_when_lemma_differs(db_session, monkeypatch):
    assert lemmatize("runnings") != "runnings"
    calls = _count_gets(db_session, monkeypatch)
    out = await lookup_word(db_session, "runnings")
    assert out.found is False
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_not_found_returns_fallback(db_session):
    out = await lookup_word(db_session, "zzzznotaword")
    assert out.found is False and out.matched_via == "none"
    assert out.entry is None
    assert out.fallback_url.endswith("/zzzznotaword")


@pytest.mark.asyncio
async def test_acronym_lowercased(db_session):
    await _seed(db_session, "cv", pos="noun")
    out = await lookup_word(db_session, "CV")
    assert out.found and out.entry.word == "cv"


@pytest.mark.asyncio
async def test_surrounding_punctuation_stripped(db_session):
    await _seed(db_session, "run")
    out = await lookup_word(db_session, "Running.")
    assert out.found and out.query == "running" and out.entry.word == "run"


@pytest.mark.asyncio
async def test_empty_query_no_crash(db_session):
    out = await lookup_word(db_session, "...")
    assert out.found is False and out.query == "" and out.entry is None
    assert out.matched_via == "none"
    assert out.fallback_url == OXFORD_BASE


@pytest.mark.asyncio
async def test_phrase_fallback_url_encoded(db_session):
    out = await lookup_word(db_session, "give up")
    assert out.found is False
    assert out.fallback_url.endswith("/give%20up")


def test_normalize_query():
    assert normalize_query("  (Word).. ") == "word"
    assert normalize_query("don't") == "don't"


def test_fallback_url_encodes():
    assert fallback_url("give up").endswith("/give%20up")


def test_fallback_url_encodes_slash():
    assert fallback_url("24/7").endswith("/24%2F7")

# Dictionary Lookup API Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Serve the "click any word" popover — one authenticated endpoint that resolves a clicked word to its Oxford dictionary entry (exact, then lemma), always returning a usable Oxford fallback link when there is no entry.

**Architecture:** The `Dictionary` table and its importer already exist (Plan 01): PK is the lowercased queried form, so most inflections (`actions`, `accused`, …) are already distinct rows. This plan adds a read path only: a pure lemma helper (simplemma), a DB lookup core that tries exact → lemma → not-found, and a thin FastAPI router under `/api/dictionary`. No schema change, no migration, no write path.

**Tech Stack:** FastAPI (async) + SQLAlchemy 2.0 (asyncpg) + Pydantic v2 + simplemma 2.0 (pure-python English lemmatizer, bundled data). Session-cookie auth via existing `get_current_user`.

**Spec:** `CLAUDE.md` → "Chế độ ôn & dictionary" (click a word → lookup `Dictionary` lowercased, try lemma; found → popover with meaning/IPA/Oxford audio; not found → link to `oxfordlearnersdictionaries.com/definition/english/{word}`).

## Global Constraints

- Python ≥ 3.12; all routes mounted under `/api`; this router under `/api/dictionary`.
- Endpoint **requires auth**: `Depends(get_current_user)` → 401 when unauthenticated (consistent with every other app route).
- Lookup keys are **lowercased** (the `Dictionary.word` PK is already lowercased by the importer).
- **Exact match wins before lemma** — inflected forms (`accused`, `worse`, `feet`) have their own correct rows, and exact-first also dodges lemmatizer errors (`worse→wrong`, `feet→foot`).
- Not-found contract: **HTTP 200** with `{found: false, …, fallback_url}` — never 404 for a missing word (reserve 4xx for bad requests / auth). The frontend always gets a link to render.
- `fallback_url` is **always** present (found or not) and is `https://www.oxfordlearnersdictionaries.com/definition/english/{url-encoded word}`.
- Do not read the 1.4 MB `oxford_dictionary.json` into any test; seed a handful of rows directly. Never touch `pdf_vocabulary/`.
- Deterministic / read-only: no new migration, no change to `Dictionary` or the importer.

## Review Focus

- **Empty / punctuation-only query** (e.g. `q="..."`, `q="  "`): after normalization the query is empty → `found:false`, no crash, a `fallback_url` still returned. → Task 2.
- **Uppercase + surrounding punctuation** (`"Running."`, `"(word)"`): normalized to `running` / `word`, then resolved via lemma/exact. → Task 2.
- **Acronym click** (`"CV"`): lowercased `cv` is an exact row (importer stored acronyms lowercased). → Task 2.
- **Multi-word / phrase selection** (`"give up"`): no exact or lemma hit → `found:false` with a correctly **URL-encoded** `fallback_url` (space encoded). → Task 2.
- **Unauthenticated request**: 401 before any lookup runs. → Task 3.

---

### Task 1: Lemma helper

**Files:**
- Create: `api/app/dictionary/__init__.py` (empty package marker)
- Create: `api/app/dictionary/lemma.py`
- Modify: `api/pyproject.toml` (add `simplemma>=2.0` to `dependencies`)
- Test: `api/tests/test_lemma.py`

**Interfaces:**
- Produces: `def lemmatize(word: str) -> str` — returns the lowercased English lemma of `word` via `simplemma.lemmatize(word, lang="en")`; input is assumed already lowercased/trimmed, output is lowercased defensively.
- Produces: `def warm_lemmatizer() -> None` — calls `lemmatize("running")` once to trigger simplemma's one-time language-data load, so the first real request does not pay it (p95 goal). Must be idempotent and never raise.

- [ ] **Step 1: Add dependency.** Add `"simplemma>=2.0",` to `dependencies` in `api/pyproject.toml`. (simplemma 2.0.0 is already installed in `.venv`; this records it.)

- [ ] **Step 2: Write the failing test** in `api/tests/test_lemma.py` (pure, no DB, no `db_session`):

```python
import pytest
from app.dictionary.lemma import lemmatize, warm_lemmatizer

@pytest.mark.parametrize("word,expected", [
    ("running", "run"), ("studies", "study"), ("ran", "run"),
    ("children", "child"), ("abandoned", "abandon"), ("played", "play"),
    ("run", "run"),            # already base -> unchanged
])
def test_lemmatize_known_inflections(word, expected):
    assert lemmatize(word) == expected

def test_lemmatize_is_lowercase():
    assert lemmatize("Running") == "run"

def test_warm_lemmatizer_is_safe():
    warm_lemmatizer()  # must not raise
```

- [ ] **Step 3: Run test to verify it fails.** Run from `api/`: `../.venv/Scripts/python -m pytest tests/test_lemma.py -v` — expect FAIL (module missing).

- [ ] **Step 4: Implement** `lemmatize(word: str) -> str` and `warm_lemmatizer() -> None` in `api/app/dictionary/lemma.py`. `lemmatize` returns `simplemma.lemmatize(word, lang="en").lower()`. `warm_lemmatizer` wraps a single `lemmatize("running")` in a try/except that swallows any error.

- [ ] **Step 5: Run the tests and make sure they pass.** Run from `api/`: `../.venv/Scripts/python -m pytest tests/test_lemma.py -v` — expect PASS.

- [ ] **Step 6: Commit.** `git add api/app/dictionary/__init__.py api/app/dictionary/lemma.py api/tests/test_lemma.py api/pyproject.toml && git commit -m "feat: dictionary lemma helper (simplemma)"`

---

### Task 2: Lookup core

**Files:**
- Create: `api/app/dictionary/lookup.py`
- Create: `api/app/schemas/dictionary.py`
- Test: `api/tests/test_lookup.py`

**Interfaces:**
- Consumes: `lemmatize` from Task 1; `Dictionary` from `app.models`.
- Produces (`app/schemas/dictionary.py`):
  - `class DictEntry(BaseModel)` with `word: str`, `pos/ipa_uk/ipa_us/audio_uk/audio_us/url: str | None`, `definitions: list | dict | None`.
  - `class LookupOut(BaseModel)` with `found: bool`, `query: str` (normalized), `matched_via: Literal["exact","lemma","none"]`, `entry: DictEntry | None`, `fallback_url: str`.
- Produces (`app/dictionary/lookup.py`):
  - `OXFORD_BASE = "https://www.oxfordlearnersdictionaries.com/definition/english/"`
  - `def normalize_query(raw: str) -> str` — lowercase, strip whitespace, strip leading/trailing characters that are not letters or digits (keep internal `'`/`-`/spaces).
  - `def fallback_url(word: str) -> str` — `OXFORD_BASE + urllib.parse.quote(word)` (empty word → `OXFORD_BASE`).
  - `async def lookup_word(db: AsyncSession, raw: str) -> LookupOut` — normalize → exact `db.get(Dictionary, q)` → if miss and `lemmatize(q) != q` try `db.get(Dictionary, lemma)` → else not-found. `matched_via` set accordingly; `entry.word` is the row's actual key (`q` or the lemma); `fallback_url` built from `q` (or `raw` when `q` empty). Must not run the lemma query when the lemma equals the query.

- [ ] **Step 1: Write the failing tests** in `api/tests/test_lookup.py`. Seed rows directly (no JSON import). Helper inserts a `Dictionary` row:

```python
import pytest
from app.models import Dictionary
from app.dictionary.lookup import lookup_word, normalize_query, fallback_url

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
    # "worse" is its own row; simplemma would wrongly lemmatize it to "wrong".
    await _seed(db_session, "worse", pos="adjective")
    out = await lookup_word(db_session, "worse")
    assert out.found and out.matched_via == "exact" and out.entry.word == "worse"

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
```

- [ ] **Step 2: Run tests to verify they fail.** Run from `api/`: `../.venv/Scripts/python -m pytest tests/test_lookup.py -v` — expect FAIL (modules missing).

- [ ] **Step 3: Implement** `app/schemas/dictionary.py` (the two models) then `app/dictionary/lookup.py` (`OXFORD_BASE`, `normalize_query`, `fallback_url`, `lookup_word`) per the Interfaces block. Build `DictEntry` from the ORM row by column (not `from_attributes` guesswork). When `q` is empty, return `found=False, matched_via="none", entry=None` and a `fallback_url` from `q` (→ `OXFORD_BASE`).

- [ ] **Step 4: Run the tests and make sure they pass.** Run from `api/`: `../.venv/Scripts/python -m pytest tests/test_lookup.py -v` — expect PASS.

- [ ] **Step 5: Commit.** `git add api/app/dictionary/lookup.py api/app/schemas/dictionary.py api/tests/test_lookup.py && git commit -m "feat: dictionary lookup core (exact -> lemma -> fallback)"`

---

### Task 3: Router + wiring

**Files:**
- Create: `api/app/api/dictionary.py`
- Modify: `api/app/main.py` (include router; warm the lemmatizer at app creation)
- Test: `api/tests/test_dictionary_api.py`

**Interfaces:**
- Consumes: `lookup_word` (Task 2), `warm_lemmatizer` (Task 1), `get_current_user`/`get_db` (`app.api.deps`), `LookupOut` (Task 2).
- Produces: `router = APIRouter(prefix="/dictionary", tags=["dictionary"])` with `GET /lookup` → `response_model=LookupOut`, signature `lookup(q: str = Query(..., min_length=1), user=Depends(get_current_user), db=Depends(get_db))` returning `await lookup_word(db, q)`. Mounted so the live path is `GET /api/dictionary/lookup?q=...`.

- [ ] **Step 1: Write the failing tests** in `api/tests/test_dictionary_api.py`. There is **no `auth_client` fixture** — the project uses the `client` fixture (async httpx client whose `get_db` is overridden to the shared, rolled-back `db_session`) and logs in by POSTing `/api/auth/register`, which sets the session cookie on `client`. Copy the `_register(client)` helper pattern from `tests/test_review_flow.py` (it POSTs to `/api/auth/register` and returns the user id). Seed `Dictionary` rows by adding them to `db_session` and `await db_session.flush()` — the client sees them because it shares that session.

```python
import pytest
from app.models import Dictionary

async def _register(client):
    r = await client.post("/api/auth/register", json={...})  # mirror test_review_flow.py exactly
    assert r.status_code in (200, 201)
    return r

async def _seed(db, word, **kw):
    db.add(Dictionary(word=word, definitions=kw.get("definitions", ["d"]), pos=kw.get("pos")))
    await db.flush()

@pytest.mark.asyncio
async def test_lookup_requires_auth(client):
    r = await client.get("/api/dictionary/lookup?q=abandon")
    assert r.status_code == 401

@pytest.mark.asyncio
async def test_lookup_found(client, db_session):
    await _seed(db_session, "abandon", pos="verb")
    await _register(client)
    r = await client.get("/api/dictionary/lookup?q=abandon")
    assert r.status_code == 200
    body = r.json()
    assert body["found"] is True and body["entry"]["word"] == "abandon"

@pytest.mark.asyncio
async def test_lookup_not_found(client):
    await _register(client)
    r = await client.get("/api/dictionary/lookup?q=zzzznotaword")
    assert r.status_code == 200
    body = r.json()
    assert body["found"] is False and body["fallback_url"].endswith("/zzzznotaword")

@pytest.mark.asyncio
async def test_lookup_lemma(client, db_session):
    await _seed(db_session, "run")
    await _register(client)
    r = await client.get("/api/dictionary/lookup?q=running")
    body = r.json()
    assert body["found"] is True and body["matched_via"] == "lemma" and body["entry"]["word"] == "run"

@pytest.mark.asyncio
async def test_lookup_requires_q(client):
    await _register(client)
    r = await client.get("/api/dictionary/lookup")
    assert r.status_code == 422
```

- [ ] **Step 2: Run tests to verify they fail.** Run from `api/`: `../.venv/Scripts/python -m pytest tests/test_dictionary_api.py -v` — expect FAIL (route 404s / module missing).

- [ ] **Step 3: Implement** `app/api/dictionary.py` (router per Interfaces) and wire it in `app/main.py`: `from app.api.dictionary import router as dictionary_router`, `api.include_router(dictionary_router)`, and call `warm_lemmatizer()` once inside `create_app()` (before `return app`), wrapped so a failure cannot block startup.

- [ ] **Step 4: Run the tests and make sure they pass.** Run from `api/`: `../.venv/Scripts/python -m pytest tests/test_dictionary_api.py -v` — expect PASS.

- [ ] **Step 5: Run the full suite.** Run from `api/`: `../.venv/Scripts/python -m pytest tests -q` — expect all green (129 + new).

- [ ] **Step 6: Commit.** `git add api/app/api/dictionary.py api/app/main.py api/tests/test_dictionary_api.py && git commit -m "feat: dictionary lookup endpoint GET /api/dictionary/lookup"`

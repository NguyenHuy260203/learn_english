# Plan 01 — Foundation, Data Model & Importers — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the backend project, the PostgreSQL+JSONB schema with deterministic IDs, and the per-book importer pipeline that idempotently loads the two first books and the Oxford dictionary.

**Architecture:** FastAPI/SQLAlchemy 2.0 project under `api/`. A relational core (Book, Section, Item, Card, User, Review, ReviewLog, Dictionary, WeeklyGoal, PointEvent, UserStreak) plus per-item JSONB `payload`. Each book has an importer adapter (`importers/<slug>.py`) registered in a registry; a shared loader UPSERTs by deterministic UUIDv5 natural key so re-import never loses `Review` history. This plan builds data + importers only — no HTTP, no FSRS, no frontend.

**Tech Stack:** Python 3.12, FastAPI (async), SQLAlchemy 2.0 (async, asyncpg), Alembic (sync psycopg driver for migrations), PostgreSQL 16, pytest + pytest-asyncio, Argon2 (argon2-cffi) and py-fsrs declared but not used here.

**Spec:** `docs/superpowers/specs/2026-12-05-ielts-phrase-trainer-design.md`

## Roadmap (phase-plans — this file is Plan 01)

Each ships working, tested software on its own; later plans are written when reached.
1. **Plan 01 — Foundation, data model & importers** *(this file)* — satisfies acceptance #1, #2.
2. Plan 02 — Auth + API foundation (session cookie + Argon2, register/login/me, rate-limit, onboarding pace).
3. Plan 03 — Review engine + session API (py-fsrs, queue builder with sibling separation + daily new-limit, grade endpoint, typed-answer tolerance, resume, p95 check).
4. Plan 04 — Dictionary lookup API (word + lemma fallback, popover payload, not-found → Oxford URL).
5. Plan 05 — Weekly goals + points/streak (WeeklyGoal suggest/create/progress, PointEvent ledger, bonus, streak, reminder).
6. Plan 06 — Frontend SPA (React+Vite+TS+Tailwind PWA: auth/onboarding, Home hybrid, browse tree, review UX both card types + cloze typing + keyboard 1–4, dictionary popover, goal screen, stats).
7. Plan 07 — Deploy & ops (docker-compose.prod: web nginx + api + db + backup; internal `/api` proxy; Alembic auto-migrate; nightly pg_dump; weekly FSRS optimise cron; perf verify).

## Global Constraints

- PostgreSQL 16 only; **no MongoDB, Redis, Celery, K8s**.
- SQLAlchemy 2.0 typed models; Alembic for all schema changes.
- `Item.id`/`Card.id`/`Section.id`/`Book.id` are **deterministic UUIDv5** over a fixed namespace; natural key uses **position/index**, never mutable text.
- Re-import is **UPSERT by natural key**; never delete-then-recreate; `Review`/`ReviewLog` key on `card_id` and must survive re-import.
- **Never load a large data file wholesale into an agent's context.** Code streams/iterates files by path; tests reference the real files by path or small fixtures — never paste file contents.
- Timezone for all week math (later plans): **Asia/Ho_Chi_Minh**, weeks start **Monday**.
- Card templates: Track A = `term_def`, `cloze`; Track B = `en_vi`, `vi_en`.

## Review Focus

- **Cloze-unmatchable item:** 80 of 1974 Track-A items have a `term` that is not a case-insensitive substring of their `example`; the importer must set `payload.cloze_match=false` for them so later review renders the example plain instead of breaking. *(Test in Task 5.)*
- **Re-import after a source text correction:** fixing a typo in a `term`/`definition_vi` must keep the same `Item.id`/`Card.id` and preserve an existing `Review` row. *(Test in Task 8.)*
- **Non-divisible Part split:** 857 phrases at Part size 20 → 43 Parts, final Part = 17 items (off-by-one boundary). *(Test in Task 6.)*
- **Oxford headword casing / not-found:** mixed-case headwords (e.g. `"CV"`) and the 10 `_meta.not_found` entries must not crash import; the lookup key is stored lowercased. *(Test in Task 7.)*
- **Two books sharing the tables:** importing the second book must not collide IDs with, or renumber the Sections of, the first (`book_slug` namespacing in every key). *(Test in Task 9.)*

---

### Task 1: Project scaffold + async DB base + pytest harness

**Files:**
- Create: `api/pyproject.toml`, `api/app/__init__.py`, `api/app/config.py`, `api/app/db.py`
- Create: `api/tests/conftest.py`, `api/tests/test_smoke.py`

**Interfaces:**
- Produces: `app.config.Settings` (pydantic-settings; reads `DATABASE_URL`, `SYNC_DATABASE_URL`, `TZ="Asia/Ho_Chi_Minh"`, pace constants `NEW_PER_DAY={"chill":5,"standard":10,"hardcore":20}`); `app.db.Base` (DeclarativeBase); `app.db.engine` (async), `app.db.session_factory` (async_sessionmaker); `conftest.db_session` fixture yielding a rolled-back `AsyncSession` against a disposable test database.

- [ ] **Step 1: Write the failing smoke test** — `tests/test_smoke.py::test_db_session_executes_select_1` asserts `await db_session.scalar(select(1)) == 1`.
- [ ] **Step 2: Run it, verify it fails** — `pytest api/tests/test_smoke.py -v` → FAIL (no `conftest`/`db` yet).
- [ ] **Step 3: Implement** `Settings`, `Base`, async `engine`/`session_factory`, and the `conftest.py` fixtures (create schema via `Base.metadata.create_all` on a test DB, yield a session in a transaction, roll back per test). Approach: use `pytest-asyncio` `asyncio_mode=auto`; test DB URL from env `TEST_DATABASE_URL`.
- [ ] **Step 4: Run it, verify it passes** — `pytest api/tests/test_smoke.py -v` → PASS.
- [ ] **Step 5: Commit** — `chore: scaffold api project + async db + pytest harness`.

---

### Task 2: ORM models + initial Alembic migration

**Files:**
- Create: `api/app/models/__init__.py`, `book.py`, `item.py`, `user.py`, `review.py`, `dictionary.py`, `gamification.py`
- Create: `api/alembic.ini`, `api/alembic/env.py`, `api/alembic/versions/0001_initial.py`
- Test: `api/tests/test_schema.py`

**Interfaces:**
- Produces the models exactly as in spec §7: `Book(id:UUID, slug:str unique, title, track:str, grouping_label:str|None, importer:str, source_file:str, order:int)`; `Section(id:UUID, book_id FK, order:int, label:str, title:str)`; `Item(id:UUID, book_id FK, section_id FK, order:int, kind:str, term:str, payload:JSONB)`; `Card(id:UUID, item_id FK, template:str, order:int)`; `User(id:UUID, email unique, password_hash, pace:str, points_total:int default 0, created_at)`; `Review(user_id FK, card_id FK, due, stability:float, difficulty:float, reps:int, lapses:int, state:int, last_reviewed, PK(user_id,card_id))`; `ReviewLog(id:UUID, user_id FK, card_id FK, rating:int, reviewed_at, ...)`; `Dictionary(word:str PK, pos, ipa_uk, ipa_us, audio_uk, audio_us, definitions:JSONB, url)`; `WeeklyGoal(id:UUID, user_id FK, week_start:date, scope_type:str, scope_ref:JSONB, target_new_cards:int, achieved_new_cards:int default 0, status:str, completed_at, UNIQUE(user_id,week_start))`; `PointEvent(id:UUID, user_id FK, type:str, points:int, meta:JSONB, created_at)`; `UserStreak(user_id PK FK, current_weeks:int default 0, best_weeks:int default 0, last_completed_week:date|None)`.

- [ ] **Step 1: Write the failing test** — `test_schema.py::test_all_tables_present` reflects the DB after `upgrade head` and asserts the 11 table names and the unique constraints on `book.slug`, `user.email`, `(weekly_goal.user_id, week_start)` and PK `(review.user_id, review.card_id)` exist.
- [ ] **Step 2: Run it, verify it fails** — FAIL (tables absent).
- [ ] **Step 3: Implement** the models, then **autogenerate then hand-check** `0001_initial.py`. Alembic `env.py` imports `Base.metadata` and uses `SYNC_DATABASE_URL` (psycopg). One line: JSONB columns use `postgresql.JSONB`; UUID PKs are `sa.Uuid`.
- [ ] **Step 4: Run it, verify it passes** — run `alembic upgrade head` against the test DB in the test, then assertions → PASS.
- [ ] **Step 5: Commit** — `feat: orm models + initial alembic migration`.

---

### Task 3: Deterministic ID helpers

**Files:**
- Create: `api/app/ids.py`
- Test: `api/tests/test_ids.py`

**Interfaces:**
- Produces: `NAMESPACE: uuid.UUID` (fixed constant); `book_id(slug)->UUID`; `section_id(slug, section_order:int)->UUID`; `item_id(slug, section_order:int, item_index:int)->UUID`; `card_id(item_id:UUID, template:str)->UUID`. All `uuid5` over a canonical `"|"`-joined string.

- [ ] **Step 1: Write the failing tests** — `test_ids.py`: `test_item_id_stable_across_calls` (same args → equal); `test_item_id_ignores_term_text` (there is no term arg, so a term edit cannot change the id — assert `item_id` signature takes only slug/section/index); `test_card_id_depends_on_template` (same item, different template → different ids); `test_namespacing` (different slug → different item id for same indices).
- [ ] **Step 2: Run, verify fail** — FAIL (module missing).
- [ ] **Step 3: Implement** the five helpers in `ids.py`.
- [ ] **Step 4: Run, verify pass** — PASS.
- [ ] **Step 5: Commit** — `feat: deterministic uuid5 id helpers`.

---

### Task 4: Importer framework (types, loader UPSERT, registry)

**Files:**
- Create: `api/app/importers/__init__.py`, `base.py`, `registry.py`
- Test: `api/tests/test_importer_framework.py`

**Interfaces:**
- Produces dataclasses: `ParsedCard(template:str, order:int)`; `ParsedItem(index:int, kind:str, term:str, payload:dict, cards:list[ParsedCard])`; `ParsedSection(order:int, label:str, title:str, items:list[ParsedItem])`; `ParsedBook(slug:str, title:str, track:str, grouping_label:str|None, importer:str, source_file:str, order:int, sections:list[ParsedSection])`.
- Produces `Importer` protocol: `slug: str`; `parse(path: str) -> ParsedBook`.
- Produces `async def load(session, parsed: ParsedBook, *, flags: list[dict]|None=None) -> ImportStats` — UPSERTs Book/Section/Item/Card by the Task 3 ids (insert-or-update; never delete existing rows for that book that still appear; items/cards no longer present MAY be left as-is in v1 — document). Returns `ImportStats(sections:int, items:int, cards:int)`.
- Produces `registry.REGISTRY: dict[str, Importer]` and `get_importer(slug)->Importer`.

- [ ] **Step 1: Write the failing tests** — using a tiny hand-built `ParsedBook` (2 sections, 3 items, 2 cards each): `test_load_inserts_counts` (stats = 2/3/6, rows present with expected deterministic ids); `test_load_is_idempotent` (load twice → same row count, same ids); `test_load_upsert_updates_mutable_fields` (change a `term`/`payload` in the ParsedBook, reload → same `Item.id`, new term stored).
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** the dataclasses, `load()` (per row: `insert(...).on_conflict_do_update(...)` via `postgresql.insert`), and the registry.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: importer framework (parsed types, upsert loader, registry)`.

---

### Task 5: Collocation importer (`all_vocabulary_merged.json`)

**Files:**
- Create: `api/app/importers/collocation_merged.py`
- Test: `api/tests/test_importer_collocation.py`

**Interfaces:**
- Consumes: Task 4 parsed types.
- Produces: `CollocationMergedImporter` with `slug="vocab-merged"`, `track="collocation"`, `grouping_label="Unit"`, registered in `REGISTRY`. `parse()` reads the dict `"1".."25"` in numeric order → one `ParsedSection` per unit (`label=f"Unit {n}"`, `title=unit["title"]`); each item (in source order) → `ParsedItem(index, kind, term, payload, cards=[ParsedCard("term_def",0), ParsedCard("cloze",1)])`. `payload` holds `sources`, `example`, `example_source`, `definition_vi`, unit `notes`, and **`cloze_match: bool`** = whether `term.lower()` is a substring of `example.lower()`.

- [ ] **Step 1: Write the failing tests** (parse the real file by path): `test_section_count==25`; `test_item_count==1974`; `test_two_cards_per_item` (every item has templates `{"term_def","cloze"}`); `test_sections_numeric_order` (unit "10" after "9", not lexicographic); `test_cloze_match_flag_count` (items with `payload["cloze_match"] is False` == 80); `test_payload_fields_present` (a known item carries `definition_vi`, `example`, `kind`).
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** `parse()`. One line: iterate keys sorted by `int(k)`.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: collocation (vocab-merged) importer`.

---

### Task 6: Common-phrases importer (`1000_common_phrases.json`)

**Files:**
- Create: `api/app/importers/common_phrases.py`
- Test: `api/tests/test_importer_phrases.py`

**Interfaces:**
- Produces: `CommonPhrasesImporter` with `slug="common-phrases"`, `track="sentence"`, `grouping_label="Part"`, registered. `parse()` splits the flat list into Parts of `PART_SIZE=20` (`label=f"Part {i}"`); each pair (source order) → `ParsedItem(index, kind="sentence", term=english, payload={"english":..., "vietnamese":...}, cards=[ParsedCard("en_vi",0), ParsedCard("vi_en",1)])`.

- [ ] **Step 1: Write the failing tests** (real file): `test_item_count==857`; `test_part_count==43`; `test_last_part_size==17`; `test_two_cards_en_vi_vi_en` (templates `{"en_vi","vi_en"}`); `test_payload_has_both_languages`.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** `parse()` with `math.ceil` Part count.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: common-phrases importer with ~20-item Parts`.

---

### Task 7: Oxford dictionary importer

**Files:**
- Create: `api/app/importers/dictionary_oxford.py`
- Test: `api/tests/test_importer_dictionary.py`

**Interfaces:**
- Produces: `async def load_dictionary(session, path: str) -> int` — reads `{_meta, entries}`, UPSERTs each entry into `Dictionary` with `word = headword.lower()` (PK), storing `pos, ipa_uk, ipa_us, audio_uk, audio_us, definitions (JSONB), url`. Ignores `_meta.not_found`. Returns count loaded.

- [ ] **Step 1: Write the failing tests** (real file): `test_entry_count==1940`; `test_lookup_is_lowercased` (headword `"CV"` is retrievable as `"cv"`); `test_not_found_ignored` (no row for `"vi"` from `_meta.not_found`); `test_entry_fields` (a known word has `definitions` list + `audio_uk` URL).
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** `load_dictionary()`.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: oxford dictionary importer (lowercased keys)`.

---

### Task 8: Idempotency & re-import preserves Review

**Files:**
- Test: `api/tests/test_import_idempotent.py` (no new source files; may add a small helper in `app/importers/base.py` if a re-parse-with-edit hook is needed)

**Interfaces:**
- Consumes: Tasks 4–6 loaders; Task 2 `Review` model.

- [ ] **Step 1: Write the failing tests:**
  - `test_reimport_stable_ids` — load `vocab-merged`, snapshot all `Item.id`/`Card.id`; load again; assert identical sets and same total counts (no new rows).
  - `test_reimport_preserves_review` — load; pick a card; insert a `Review(user, card, ...)`; re-load; assert the `Review` row still exists and its `card_id` is unchanged.
  - `test_text_correction_keeps_id` — load; construct a `ParsedBook` identical except one item's `term` string edited; `load()` it; assert that item's `Item.id` is unchanged and the term text updated, and any `Review` on its cards survives.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** only what the tests need (likely nothing beyond Task 4's UPSERT; if a test needs an edited re-parse, add a tiny `override` param to a test helper, not to production `parse`).
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `test: prove idempotent re-import preserves ids and Review`.

---

### Task 9: CLI entrypoint + full-data integration

**Files:**
- Create: `api/app/cli.py`
- Test: `api/tests/test_cli_integration.py`

**Interfaces:**
- Produces: `python -m app.cli import <slug> <path>`, `python -m app.cli import-dictionary <path>`, and `python -m app.cli import-all <pdf_vocabulary_dir>` (loads `vocab-merged`, `common-phrases`, dictionary). Uses `get_importer` + `load`. Idempotent.

- [ ] **Step 1: Write the failing test** — `test_import_all_counts`: run `import-all` against the real `pdf_vocabulary/` dir (through the function, not a subprocess) into the test DB, then assert via DB queries: 2 Books; `vocab-merged` → 25 Sections, 1974 Items, 3948 Cards; `common-phrases` → 43 Sections, 857 Items, 1714 Cards; 1940 Dictionary rows; and that the two books' Section `order`s are independent (both start at 1) — the §Review-Focus namespacing check.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** `cli.py` (argparse). One line: open an async session, call loaders in order, print `ImportStats`.
- [ ] **Step 4: Run, verify pass** — also run `import-all` a second time in the test and assert counts unchanged (idempotent at CLI level).
- [ ] **Step 5: Commit** — `feat: import CLI + full-data integration proving acceptance #1 and #2`.

---

## Acceptance for Plan 01

- `import-all` loads 25 Sections / 1974 Items / 3948 Cards for the collocation book and 43 Parts / 857 Items / 1714 Cards for the sentence book, plus 1940 Dictionary rows.
- Re-import changes no `Item.id`/`Card.id` and loses no `Review`.
- 80 cloze-unmatchable items are flagged `payload.cloze_match=false`.
- All tests green: `pytest api/tests -v`.

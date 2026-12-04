# IELTS Phrase Trainer — Design Doc

Date: 2026-12-05
Status: Draft for approval

## 1. Intent & why

A web app for actively learning English from books, Anki-style spaced
repetition (FSRS). Goal: learners **produce** vocabulary/phrases in the
IELTS exam and in conversation, not just recognise them. Runs entirely in
Docker on one VPS, serving ≥50 users, each with independent progress.

Two learning tracks, each holding several books; **every book has a
different source schema**, so each book is loaded by its own importer
adapter — nothing is hardcoded to the first book.

- **Track A — Collocation / chunk** (first book: `all_vocabulary_merged.json`).
- **Track B — Sentence** (first book: `1000_common_phrases.json`).

On top of review, a **weekly goal + gamification** layer keeps learners
coming back and lays the foundation for a future leaderboard.

## 2. Goals

- Import both first books with **stable, deterministic IDs**; re-import is
  idempotent UPSERT that never loses `Review` (FSRS) history.
- FSRS scheduling per **Card × User**; Again/Hard/Good/Easy, keys 1–4;
  daily new-card limit; due counts; save & resume a session; study by
  Section or mixed-due across Sections.
- Click **any word** in term/example/definition → Oxford dictionary
  popover (meaning + IPA + UK/US audio), or a link to Oxford when absent.
- Weekly goal: pick a scope, learn X **new** cards that week; reminder if
  no goal yet; suggestion scaled to the user's pace; points on progress +
  completion bonus + weekly streak multiplier (ledger-based, leaderboard-ready).
- Multi-user: open self-registration (email + password, Argon2, session
  cookie). All progress per-user.
- Perf: p95 API < 50 ms on the grade-card action; open a session < 300 ms.
- Data correctness for phrases/collocations is absolute.

## 3. Non-goals / anti-goals

- **Non-goals (v1):** no source-book audio (Oxford word audio is fine); no
  runtime AI content generation; no Redis/Celery/K8s; no email sending
  (so no email verification — email is just a login identifier); **no
  leaderboard UI yet** (schema is designed so it needs no DB change later);
  books beyond the two first ones (`pdf_wordlist_and_examples.json`,
  `pdf_notes_collocations_writing.json`) are future, out of v1 scope.
- **Anti-goals (failure even if it "works"):** losing a learner's FSRS
  history on re-import; corrupted/duplicated phrase data; a review loop that
  breaks when a `term` isn't found verbatim in its example; hardcoding
  "Unit" so a flat or lesson-based book can't be added without a schema change.

## 4. Constraints (locked by CLAUDE.md — not re-opened)

- **Frontend:** React + Vite + TypeScript + Tailwind, PWA, keyboard-first.
- **API:** FastAPI (async) + SQLAlchemy 2.0 + Alembic.
- **DB:** PostgreSQL 16, relational core + JSONB payload (NOT MongoDB).
- **SRS:** py-fsrs, parameters optimised per user.
- **Auth:** session cookie + Argon2.
- **Deploy:** one VPS, docker-compose.prod; nginx-proxy + acme-companion
  (auto HTTPS, Let's Encrypt), app joins external network `main`, set
  `VIRTUAL_HOST` + `LETSENCRYPT_HOST`; Alembic auto-migrates on deploy;
  nightly `pg_dump` backup in its own container.
- **Workflow:** superpowers (brainstorming → plans → TDD → systematic
  debugging → verification); multi-agent to protect the context window;
  never load large data files wholesale into context.

## 5. Approaches considered (serving topology)

The stack above is fixed, so the real build fork was how the app is packaged
and served.

- **A1 — FastAPI serves the built SPA (one `app` container).** Fewest parts,
  same-origin, simplest cookies/PWA. Rejected by the decision below.
- **A2 — Separate `web` (nginx static SPA) + `api` (FastAPI) containers. ✅ CHOSEN.**
  `web` serves the built SPA and reverse-proxies `/api/*` internally to
  `api:8000`, so browser traffic is **same-origin** (first-party cookie, no
  CORS). Outer nginx-proxy + acme-companion terminate HTTPS to `web`.
  Trade-off: one more container and an internal proxy rule, in exchange for a
  clean web/API split that can scale independently later.
- **A3 — SSR (Next-style).** Rejected: contradicts the locked React+Vite SPA.

**Containers:** `web`, `api`, `db`, `backup` on external network `main`.
`api` runs Alembic migrations on startup, then serves. Build sequencing
(importers → auth → review engine → UI → goals/points → cron/backup/perf)
is left to the implementation plan.

## 6. Decisions locked with the product owner

1. **Home = hybrid (C):** a prominent **"Due today (all mixed)"** entry
   **and** a browse tree Track → Book → Section (Unit/Part) with due/new
   badges for scoped study.
2. **Weekly goal measures new cards (①):** "learn X **new** cards this week"
   within a chosen scope (whole book / one Section / a hand-picked set of
   cards). Counting is **in cards** (not items). Suggested X = pace × 7,
   capped at new cards remaining in scope.
3. **Points = progress + completion bonus + streak (③):** each new card
   learned → base points; reaching 100% of the weekly goal → completion
   bonus; consecutive 100% weeks → streak multiplier. All via a `PointEvent`
   ledger plus a denormalised per-user total (leaderboard-ready).
4. **Auth = open self-registration (A):** email + password (Argon2), session
   cookie; no email verification. First login → onboarding: pick pace →
   Home.
5. **Pace presets** double as the **daily new-card limit**: chill ≈ 5/day,
   standard ≈ 10/day, hardcore ≈ 20/day (tunable). Weekly-goal suggestion =
   pace × 7.
6. **Week boundary:** weeks start **Monday**, fixed timezone
   **Asia/Ho_Chi_Minh** (no per-user timezone). The "create a goal" reminder
   shows from the start of a new week until a goal exists.
7. **Streak rule:** streak = consecutive weeks hitting 100%; a week with no
   goal, or a goal <100%, resets streak to 0; multiplier rises per streak
   week with a cap (e.g. ×1.0 → +0.1/week → cap ×2.0; numbers tunable).

### Data finding (corrects BUILD_PROMPT acceptance criterion)

`all_vocabulary_merged.json` actually has **25 units** (keys `"1".."25"`),
not 12. Total is still **1974 items**, 0 missing `example`/`definition_vi`.
So the acceptance target is **25 Sections, 1974 Items, 2 Cards each**, not
"12 Section". `kind` distribution: phrase_chunk 651, nouns 555, adjectives
323, verbs 245, collocation 149, word 41, adverbs 10.
`1000_common_phrases.json` = **857** flat `{english, vietnamese}` pairs.
`oxford_dictionary.json` = **1940** entries (+ `_meta.not_found` of 10),
headwords may be mixed-case (e.g. `"CV"`).

## 7. Data model

Relational core (FSRS/transactions/due queries) + JSONB payload (per-book
content). PostgreSQL only.

```
Book(id, slug UNIQUE, title, track[collocation|sentence],
     grouping_label["Unit"|"Part"|"Lesson"|null], importer, source_file, order)
Section(id, book_id, "order", label, title)          -- generic grouping layer
Item(id, book_id, section_id, "order", kind, term, payload JSONB)   -- id STABLE
Card(id, item_id, template, "order")                 -- one item → N cards; id STABLE
User(id, email UNIQUE, password_hash, pace[chill|standard|hardcore],
     points_total, created_at)
Review(user_id, card_id, due, stability, difficulty, reps, lapses, state,
       last_reviewed, PRIMARY KEY(user_id, card_id))  -- FSRS state per user×card
ReviewLog(id, user_id, card_id, rating, reviewed_at, ...)  -- FSRS log, for per-user optimisation
Dictionary(word PK, pos, ipa_uk, ipa_us, audio_uk, audio_us,
           definitions JSONB, url)
WeeklyGoal(id, user_id, week_start[date, Monday],
           scope_type[book|section|cardset], scope_ref JSONB,
           target_new_cards, achieved_new_cards, status[active|completed],
           completed_at, UNIQUE(user_id, week_start))
PointEvent(id, user_id, type[new_card|goal_bonus|streak], points, meta JSONB,
           created_at)
UserStreak(user_id PK, current_weeks, best_weeks, last_completed_week)
```

Notes:
- `grouping_label` drives UI wording; not hardcoded to "Unit".
- `scope_ref` holds e.g. `{book_slug}`, `{section_id}`, or `{card_ids:[...]}`.
- `achieved_new_cards` is incremented when a user learns a new card that falls
  in the goal's scope (counted once per card, first time it leaves the "new"
  state).
- `points_total` + `UserStreak` are denormalised aggregates; `PointEvent` is
  the source-of-truth ledger so a future leaderboard needs no schema change.

### Stable IDs (critical)

`Item.id` and `Card.id` are **deterministic** (UUIDv5 over a canonical string).
To keep IDs stable when the **source text is corrected** (a typo fix in a
`term` or `definition_vi` must NOT orphan FSRS history), the natural key uses
**position**, not mutable text: `(book_slug, section.order,
item-index-within-section, template)` for **both** books. Re-import is
**UPSERT by natural key**, never delete-then-recreate; `Review` is keyed on
`card_id`, so re-seeding never disturbs progress.

Trade-off (accepted): inserting/reordering items inside a Section would shift
indices and thus IDs. Source books are treated as stable, ordered lists; a
genuine reorder is a rare, explicit migration, not a normal re-import. (This
is the "term/index" choice CLAUDE.md left open, resolved to index.)

### Card templates per track

- **Track A (collocation):** 2 cards. (1) `term` → `definition_vi` + info
  (kind, sources); grade 1–4. (2) `example` with the `term` **cloze**-blanked;
  learner **types the hidden term** (same tolerance matching as Track B), then
  self-rates 1–4. (Resolves a doc/CLAUDE.md conflict — CLAUDE.md: "khoét cụm
  cho người học **gõ lại**" — in favour of type-to-recall, matching the
  active-production intent.)
- **Track B (sentence):** 2 cards. (1) EN → VI, (2) VI → EN; learner **types**
  the answer, graded with tolerance (case, punctuation, extra whitespace
  ignored), then still self-rates 1–4 to feed FSRS.

### Sibling-card scheduling (resolved)

An item's two cards are **siblings**. To avoid one sibling leaking the other's
answer (Track B card 1 EN→VI reveals card 2 VI→EN; milder for Track A), the
queue-builder **never shows both siblings in the same review session**; the
second sibling becomes eligible no earlier than the next session/day. New
items are introduced one sibling at a time.

**Pace / goal counting unit (resolved): count in CARDS.** Pace numbers and
weekly-goal targets are measured in new **cards** (chill ≈ 5 new cards/day ≈
2–3 items). The daily new-card limit and `WeeklyGoal.target_new_cards` /
`achieved_new_cards` are all in cards. Because siblings never share a session,
a day's new cards may span items whose other sibling appears the next day.

## 8. Importer pipeline (per-book adapter)

Each book = one adapter in `importers/<book_slug>.py`; a registry maps
`book_slug → importer`. Common fields → columns; book-specific → `payload`.
Pipeline (idempotent): **validate schema → normalise → de-duplicate → flag
"needs manual review" → UPSERT into Postgres**.

- `all_vocabulary_merged.json` adapter: dict `"1".."25"` → 25 Sections
  (`grouping_label="Unit"`, Section.title from the unit `title`); each item →
  Item + 2 Cards; `payload` keeps `sources`, `example_source`, `kind`,
  unit `notes`.
- `1000_common_phrases.json` adapter: flat list → auto-split into **Parts of
  ~20** (`grouping_label="Part"`); each pair → Item + 2 Cards (EN→VI, VI→EN).

## 9. Dictionary lookup

Click any word in term/example/definition → look up `Dictionary` by
lowercased word, then try a **lemma** fallback. Found → popover (definitions,
IPA, UK/US audio play buttons from `audio_uk/us`). Not found → open
`https://www.oxfordlearnersdictionaries.com/definition/english/{word}`. Cloze
bolding matches the `term` as a case-insensitive substring; if it doesn't
match verbatim, render the example plain (no broken markup).

**Audio (resolved):** UK/US clips are played **directly from the Oxford CDN
URLs** (`audio_uk/us`) in v1 — no local caching, no extra import step or
volume. Consequence: audio is unavailable when the installed PWA is offline;
that is acceptable for v1. Caching the ~1940 clips same-origin is a documented
future option needing no schema change.

## 10. Screens & flows

- **Auth:** Register / Login (email + password). Lightweight **rate-limiting**
  on register/login (in-process or a small DB-backed counter — no Redis) to
  blunt spam/enumeration on the open, unverified endpoints.
- **Onboarding (first login):** pick pace (chill / standard / hardcore) → Home.
- **Home (hybrid C):** big "Review N due today" (mixed across books) + weekly-goal
  card (progress ring, points, streak) + browse tree Track → Book → Section with
  due/new badges. Reminder banner at the top when a new week has no goal.
- **Weekly goal:** pick scope (book / Section / hand-pick cards) + target
  (pre-filled from pace), confirm. Shows progress during the week; awards
  points/bonus/streak on completion.
- **Review session:** card front → reveal/type → grade (1–4, keyboard-first) →
  next; optimistic grading; progress and due count; resumable. Click-word
  dictionary popover available on any card.
- **Profile/stats (light):** pace (editable), points total, current/best streak.

## 11. FSRS

py-fsrs schedules per Card × User. `ReviewLog` stores each rating. Daily
new-card limit = the user's pace.

**Optimiser (resolved):** every user starts on py-fsrs **default parameters**
(cold-start: ≥50 fresh users have no history for weeks). A **weekly cron**
(own lightweight container, no Celery) re-optimises parameters **per user only
once that user has ≥ a review threshold** (e.g. ~400 logged reviews; tunable);
below the threshold it leaves defaults untouched. If the py-fsrs optimiser
pulls in a heavy ML dependency (e.g. torch), that dependency is isolated to the
cron image only (never the `api` image) — and if it proves too heavy for a
single VPS, v1 ships default parameters for everyone and the per-user optimiser
is deferred, with no schema change required to turn it on later.

## 12. Left to the builder

- Exact point values, streak multiplier curve, pace numbers (seeded as
  constants, tunable).
- Lemma strategy for dictionary fallback (simple suffix rules vs a small
  lemmatiser) — builder's call, kept server-side and cheap.
- Part size for the flat book (~20; builder may tune).
- "Needs manual review" flag storage detail and admin surfacing (minimal).
- Precise cloze rendering for multi-word / partially-matching terms.
- Session resume granularity (per-card vs per-session checkpoint).
- The FSRS review-threshold number and rate-limit thresholds (seeded, tunable).

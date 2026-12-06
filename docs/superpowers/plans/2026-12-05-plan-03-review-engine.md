# Plan 03 — Review engine (FSRS scheduling, due queue, grading, study session)

Spec: docs/superpowers/specs/2026-12-05-ielts-phrase-trainer-design.md (binding authority)
Branch: feat/ielts-phrase-trainer (continues from Plan 02 tip 1a9fbeb; in-place). Alembic head = 0002.
Execution: subagent-driven. Plans 01 (foundation+importers) + 02 (auth+API) complete underneath; 83 tests green.

## What this plan builds
The active-recall review loop: FSRS scheduling per `Card × User`, a one-request study queue (due reviews + capped new cards), grading (Again/Hard/Good/Easy → next schedule), and the counts the Home screen needs. No gamification writes here (points / weekly goal / streak = Plan 05); no frontend (Plan 06).

## Global constraints (every task)
- All review routes live under `/api/review/*` (and are wired into the existing `/api` router in `app/main.py`).
- Every review route REQUIRES auth: `user: User = Depends(get_current_user)` (Plan 02). No/stale session → 401 (inherited), never 500.
- All datetimes are timezone-aware UTC. "now" = `datetime.now(timezone.utc)`.
- "Today" / day boundary is computed in `settings.TZ` (Asia/Ho_Chi_Minh), not UTC. A day runs local-midnight→local-midnight, converted to a UTC window for queries.
- Counting is **by cards** (one Item yields N Cards; each Card schedules independently).
- A **new (unseen) card** = a `Card` with NO `Review` row for this user. Reviewing it the first time CREATES the Review row (UPSERT by `(user_id, card_id)` — never delete; FSRS history lives in `Review` + `ReviewLog`, keyed by card, so re-seeding content never erases progress).
- FSRS via py-fsrs (`fsrs` v5 API): `Scheduler`, `Card`, `Rating(Again=1,Hard=2,Good=3,Easy=4)`, `State(Learning=1,Review=2,Relearning=3)`. One module-level default `Scheduler`. **Per-user parameter optimization is DEFERRED** (needs stored params + a training job; not v1 — note only).
- `Review.state` stores the FSRS `State` int (1/2/3). `Review.reps`/`lapses` are OUR counters (FSRS v5 Card has neither): reps += 1 each grade, lapses += 1 when rating==Again. The column default `state=0` is an unused sentinel; grading always sets a real state.
- Keep migration↔model parity (`test_migration_parity`) empty after any schema change.
- Perf intent (not load-tested here): open-session = ONE query round for the whole queue; grade = single upsert + single insert. Keep queries index-backed (`ix_review_user_due`).

## Design decisions (locked, so tasks don't re-litigate)
- **`Review.step` MUST be persisted.** FSRS `Card.step` tracks position within `learning_steps`/`relearning_steps`. The current `Review` model omits it, so a card in Learning/Relearning would reset to step 0 on every reconstruct → wrong intervals. Task 1 adds `Review.step: int | None` + migration `0003`.
- **No session table.** The queue is recomputed from (due reviews + new budget) on each open, so "save & resume a session" is implicit: graded cards leave the due set and the new-budget shrinks. Simpler and stateless; revisit only if a real need appears.
- **New-per-day budget governs the QUEUE, not grading.** The queue serves at most `remaining_new_today` new cards. A direct grade of a new card still succeeds and still counts toward today's introductions (clients only grade what the queue served). Documented, not enforced as a hard block.
- **"New introduced today"** = count of cards whose FIRST `ReviewLog` for this user falls in today's local-day window. Decoupled from Plan 05; no extra column. (If this query becomes hot, a persisted `introduced_on` is the future optimization — not now.)
- **Fuzzing off in the wrapper by default is NOT changed** (production keeps FSRS default `enable_fuzzing=True` for healthy interval spread); instead the wrapper exposes a way to build a non-fuzzing scheduler so TESTS are deterministic. Tests assert state/ordering and due-is-in-the-future/!=now, not exact fuzzed timestamps.
- **Cloze rendering is NOT done here.** The queue serves the payload fields the client needs (term, example, example_source, definition_vi, cloze target + `cloze_match` flag, template); blanking/bolding is Plan 06.

## Data-model touch (Task 1 only)
```
Review: + step: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)   # FSRS Card.step; NULL for Review state (no step)
```
Migration `0003_review_step`: revision "0003", down_revision "0002"; `op.add_column("review", sa.Column("step", sa.Integer(), nullable=True))`; downgrade drops it. Nullable, no server_default (steps are None in Review state), so parity stays empty.

---

### Task 1: FSRS wrapper + Review↔Card mapping + `Review.step` column (migration 0003)

**Files:**
- Create: `api/app/review/__init__.py`, `api/app/review/fsrs.py`
- Modify: `api/app/models/review.py` (add `step` column)
- Create: `api/alembic/versions/0003_review_step.py`
- Test: `api/tests/test_fsrs.py`, `api/tests/test_review_step_migration.py` (or fold the parity assertion into the existing `test_migration_parity`)

**Interfaces (`app/review/fsrs.py`):**
- `RATINGS = {1:Rating.Again, 2:Rating.Hard, 3:Rating.Good, 4:Rating.Easy}`; `to_rating(n:int) -> Rating` (raise ValueError for n∉1..4).
- `default_scheduler(*, fuzzing: bool = True) -> Scheduler` (module-level `SCHEDULER = default_scheduler()`; tests build `default_scheduler(fuzzing=False)`).
- `new_fsrs_card(now) -> fsrs.Card` — a fresh card (State.Learning, step 0, stability/difficulty None, due=now).
- `fsrs_card_from_review(review) -> fsrs.Card` — rebuild from a Review row: state=State(review.state), step=review.step, stability/difficulty (treat ≤0/None as None), due=review.due, last_review=review.last_reviewed.
- `apply(scheduler, card, rating:int, now) -> (fsrs.Card, fsrs.ReviewLog)` — wraps `scheduler.review_card(card, to_rating(rating), review_datetime=now)`.
- `review_fields_from_card(card) -> dict` — {state:int(card.state), step:card.step, stability:card.stability, difficulty:card.difficulty, due:card.due, last_reviewed:card.last_review}.

**TDD steps:**
- [ ] Write failing tests (`test_fsrs.py`, pure unit, no DB, use `default_scheduler(fuzzing=False)`):
  - `test_to_rating_maps_and_rejects` (1..4 → Rating; 0 and 5 raise ValueError).
  - `test_new_card_good_schedules_future` — new card + Good → returned due > now, state is a valid State int, stability set.
  - `test_again_vs_good_ordering` — from the same fresh card, Again's due ≤ Good's due (Again reschedules sooner).
  - `test_roundtrip_review_fields` — build fields from a card, construct a Review-like object, rebuild the fsrs.Card via `fsrs_card_from_review`, and confirm state/step/stability/difficulty/due survive (step in particular is preserved).
  - `test_lapse_semantics` — reps/lapses are the caller's job; assert the wrapper itself doesn't touch them (documented) — or just assert `apply` returns a ReviewLog with the rating.
- [ ] Run → RED.
- [ ] Implement wrapper + `Review.step` column + migration 0003.
- [ ] Run `test_fsrs.py` → pass; run `tests/test_migration_parity.py` → still empty/green; full suite → no regression.
- [ ] Commit — `feat: fsrs scheduler wrapper + Review.step column (migration 0003)`.

---

### Task 2: Day-boundary clock + new-per-day budget service

**Files:**
- Create: `api/app/review/clock.py`, `api/app/review/budget.py`
- Test: `api/tests/test_clock.py`, `api/tests/test_budget.py`

**Interfaces:**
- `clock.day_window_utc(now, tz_name) -> (start_utc, end_utc)` — the UTC bounds of the local calendar day containing `now` (use `zoneinfo.ZoneInfo`). `clock.local_today(now, tz_name) -> date`.
- `budget.new_introduced_today(db, user_id, now, tz_name) -> int` (async) — count of cards whose FIRST `ReviewLog` for `user_id` is within today's local window. (NOT EXISTS an earlier ReviewLog for the same card, AND this first one's `reviewed_at` ∈ today-window.)
- `budget.remaining_new_today(db, user, now) -> int` — `max(0, settings.NEW_PER_DAY[user.pace] - new_introduced_today(...))`.

**TDD steps:**
- [ ] Failing tests:
  - `test_clock.py` (pure): a `now` just after local midnight and just before — window covers exactly the local day; DST-free TZ so bounds are stable; window is tz-aware UTC and end-start == 24h.
  - `test_budget.py` (DB, via `db_session`): seed a user + a couple of cards + ReviewLog rows; a card first-reviewed yesterday (local) does NOT count; one first-reviewed today DOES; a card reviewed twice today counts once; `remaining_new_today` caps at NEW_PER_DAY[pace] and floors at 0 when over.
- [ ] RED → implement → GREEN; full suite green.
- [ ] Commit — `feat: local day-boundary clock + new-per-day budget`.

---

### Task 3: Due-queue service + GET /api/review/queue

**Files:**
- Create: `api/app/review/queue.py`, `api/app/api/review.py` (router), `api/app/schemas/review.py` (DTOs)
- Modify: `api/app/main.py` (include the review router under /api)
- Test: `api/tests/test_queue.py`

**Interfaces:**
- DTO `QueueCard`: `card_id, item_id, track (Book.track: collocation|sentence), template, kind, term, is_new: bool, due: datetime | None, payload: dict`. **Carry the whole `Item.payload` JSONB** (content, no secret) rather than enumerating fields — the two books have DIFFERENT payload shapes (collocation: term/example/example_source/definition_vi/cloze target + `cloze_match`; sentence/common-phrases: english/vietnamese). The client renders per `track`+`template`; the API must not assume fields exist. Build via explicit construction from the ORM row.
- DTO `QueueOut`: `{cards: list[QueueCard], due_count: int, new_remaining: int}`.
- `queue.build_queue(db, user, now, *, book_slug: str | None, section_id: UUID | None, limit: int | None) -> QueueOut`:
  - Due part: `Review` rows for user with `due <= now` (any state), ordered by `due` asc, joined to Card+Item for payload.
  - New part: Cards with NO Review row for user, ordered by (Book.order, Section.order, Item.order, Card.order), capped at `remaining_new_today(user)`; optional scope filter by `book_slug` and/or `section_id`.
  - `due_count` = number of due cards; `new_remaining` = remaining budget AFTER this queue's new cards would be introduced (or simply the current remaining — document which; prefer: current remaining budget).
- Route `GET /api/review/queue?book=<slug>&section=<uuid>&limit=<int>` → 200 `QueueOut` for the current user.

**TDD steps:**
- [ ] Failing tests (DB + `client`; register a user first for a real session):
  - `test_queue_new_user_gets_pace_new_cards` — fresh user, `GET /api/review/queue` → `new_remaining`==NEW_PER_DAY[pace] and the queue's new cards count == min(pace, available), ordered by section/item/card order (assert the first card is the first item's first template).
  - `test_queue_scope_by_book` — `?book=<slug>` only returns cards from that book.
  - `test_queue_due_after_grade` — after a card is graded to a past-due state (or seed a Review with due<=now), it appears in the due part.
  - `test_queue_requires_auth` — no session → 401.
  - `test_queue_respects_new_budget` — seed today's introductions so remaining is small; queue serves no more new than remaining.
- [ ] RED → implement → GREEN; full suite green.
- [ ] Commit — `feat: study queue service + GET /api/review/queue`.

---

### Task 4: Grade endpoint POST /api/review/grade

**Files:**
- Modify: `api/app/api/review.py`, `api/app/review/queue.py` or a new `api/app/review/grade.py` (grade service), `api/app/schemas/review.py` (grade DTOs)
- Test: `api/tests/test_grade.py`

**Interfaces:**
- DTO `GradeIn`: `{card_id: UUID, rating: int, duration_ms: int | None}` with `rating` constrained to 1..4 (pydantic `conint`/`Literal[1,2,3,4]` → invalid → 422).
- DTO `GradeOut`: `{card_id, due, state, reps, lapses, is_new_introduced: bool}`.
- `grade.grade_card(db, user, card_id, rating, duration_ms, now) -> GradeOut`:
  - 404 if `card_id` is not a real Card.
  - Load existing `Review` for (user, card). `is_new_introduced = (review is None)`.
  - Build fsrs card: `new_fsrs_card(now)` if new else `fsrs_card_from_review(review)`.
  - `apply(SCHEDULER, card, rating, now)`; compute new review fields; reps = (review.reps if review else 0)+1; lapses = (review.lapses if review else 0) + (1 if rating==1 else 0).
  - UPSERT the Review row (insert or update by PK (user,card); never delete). INSERT a `ReviewLog` (id=uuid4, user, card, rating, reviewed_at=now, post-review state/stability/difficulty, duration_ms).
  - Commit; return GradeOut.
- Route `POST /api/review/grade` → 200 `GradeOut`.

**TDD steps:**
- [ ] Failing tests (DB + `client`):
  - `test_grade_new_card_creates_review_and_log` — grade a new card Good → 200, `is_new_introduced` True, a Review row exists (reps==1) and exactly one ReviewLog row; due in the future.
  - `test_grade_again_marks_lapse_and_soon` — grade Again on a card already in Review state → lapses increments; due sooner than a Good would give.
  - `test_regrade_updates_not_duplicates_review` — grade the same card twice → still ONE Review row (PK), TWO ReviewLog rows, reps==2.
  - `test_grade_unknown_card_404`; `test_grade_invalid_rating_422` (rating 0/5/"x"); `test_grade_requires_auth_401`.
- [ ] RED → implement → GREEN; full suite green.
- [ ] Commit — `feat: grade endpoint POST /api/review/grade (fsrs apply + review/log upsert)`.

---

### Task 5: Counts endpoint GET /api/review/counts

**Files:**
- Modify: `api/app/api/review.py`, `api/app/schemas/review.py`
- Test: `api/tests/test_counts.py`

**Interfaces:**
- DTO `CountsOut`: `{due_now: int, new_remaining_today: int, learning: int}` (learning = Review rows in Learning/Relearning state for the user, optional but cheap — or drop if it complicates; keep due_now + new_remaining_today as the required pair).
- Route `GET /api/review/counts` → 200 `CountsOut` for current user: `due_now` = Review rows with due<=now; `new_remaining_today` = `remaining_new_today(user)`.

**TDD steps:**
- [ ] Failing tests:
  - `test_counts_fresh_user` — new user: due_now==0, new_remaining_today==NEW_PER_DAY[pace].
  - `test_counts_after_intro` — after grading some new cards today, new_remaining_today drops by that many; due_now reflects any due.
  - `test_counts_requires_auth_401`.
- [ ] RED → implement → GREEN; full suite green.
- [ ] Commit — `feat: review counts endpoint GET /api/review/counts`.

---

### Task 6: End-to-end integration test + wiring verification

**Files:**
- Test: `api/tests/test_review_flow.py`

**Interfaces:** none new — proves the whole loop over the async client.

**TDD steps:**
- [ ] Write `test_review_flow.py`:
  - `test_full_review_loop` — register (pace standard) → `GET /api/review/counts` shows new_remaining==10, due_now==0 → `GET /api/review/queue` returns 10 new cards (and due set empty) → grade each Good via `POST /api/review/grade` → counts: new_remaining==0; a fresh queue returns 0 new (budget spent) and the graded cards are scheduled in the future (not due_now).
  - `test_scheduling_persists` — grade a card, reopen queue later-than-due (seed/force due<=now via a second grade or a Review with past due) and confirm it reappears in the due part.
- [ ] Run → pass (this task may be GREEN-first if Tasks 1-5 are correct; if it fails, that's a real integration gap — fix it in the owning module, not by weakening the test).
- [ ] Full suite green.
- [ ] Commit — `test: end-to-end review loop (queue → grade → counts → reschedule)`.

---

## Acceptance for Plan 03
- FSRS scheduling works per Card×User via py-fsrs; Again/Hard/Good/Easy (1–4) map correctly and `step` is persisted so learning steps advance (migration 0003, parity intact).
- `GET /api/review/queue` opens a study session in one request: due reviews + up to `NEW_PER_DAY[pace]` new cards/day, ordered by book/section/item/card, scope-filterable; auth-required.
- `POST /api/review/grade` applies FSRS, UPSERTs the Review row (never deletes → FSRS history preserved on re-seed) and appends a ReviewLog; unknown card 404, bad rating 422, no session 401.
- `GET /api/review/counts` gives due_now + new_remaining_today for the Home screen; day boundary respected in Asia/Ho_Chi_Minh.
- No gamification writes (points/goal/streak) and no cloze rendering here — owned by Plans 05 / 06.
- Full suite green (Plans 01+02's 83 + Plan 03's new tests).

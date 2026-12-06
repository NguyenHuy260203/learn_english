# Weekly Goals + Points + Streak Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reward learning progress — award points when a learner introduces a new card, track a weekly new-card goal per scope, and grow a weekly streak for consecutive 100% weeks, all exposed to the Home screen via a goals API.

**Architecture:** The schema already exists (Plan 01 migration `0001`: `weekly_goal`, `point_event`, `user_streak`, `user.points_total`) — this plan is award logic + goal endpoints only, **no migration**. The award seam is `grade_card`'s `is_new_introduced`, which is true exactly once per (user, card), so each card counts toward a goal at most once with no extra dedup. `PointEvent` is the ledger; `user.points_total` and `UserStreak` are denormalized aggregates kept in sync in the same transaction. Streak is evaluated lazily at completion (no cron): consecutive if the previous completion was last week, else it restarts at 1.

**Tech Stack:** FastAPI (async) + SQLAlchemy 2.0 (asyncpg) + Pydantic v2 + zoneinfo. Session-cookie auth via existing `get_current_user`.

**Spec:** `docs/superpowers/specs/2026-12-05-ielts-phrase-trainer-design.md` (§2 goals, design decisions 2/3/5/6/7, data model, deferred-items). Binding points: weekly goal measures **new cards** (count in cards, suggested target = pace × 7); points = base-per-new-card + completion bonus + streak; streak = consecutive 100% weeks, reset by a missed/incomplete week; weeks start **Monday**, timezone **Asia/Ho_Chi_Minh**; **exact point values and the streak multiplier curve are config/env, not hardcoded in logic.**

## Global Constraints

- Python ≥ 3.12. All routes under `/api`; this plan's router under `/api/goals`. Endpoints **require auth** (`Depends(get_current_user)` → 401).
- **No schema change, no migration** — the three tables and `user.points_total` already exist. Do not alter models or add a migration. Keep the existing suite (159 tests) green.
- **Count in CARDS.** A card counts toward a goal the first time it is introduced — i.e. when `grade_card` returns `is_new_introduced=True` — counted at most once per card. Re-grading an already-seen card awards nothing.
- **Point values & streak curve come from config** (env-tunable), never literals in logic: `POINTS_PER_NEW_CARD`, `GOAL_COMPLETION_BONUS`, `STREAK_STEP`, `STREAK_CAP` in `settings`.
- Week boundary: Monday, `settings.TZ` (Asia/Ho_Chi_Minh). "now" is always tz-aware UTC (`datetime.now(timezone.utc)`); helpers raise `ValueError` on a naive `now` (mirror `app/review/clock.py`).
- **Awards are atomic with the grade.** The new-card award runs inside the same transaction as the Review insert, before the single `commit()`. The `IntegrityError` concurrent-first-grade fallback path awards nothing (it resolves to `is_new_introduced=False`).
- **Streak is lazy, no cron:** computed at completion from `UserStreak.last_completed_week` — `prev_monday = goal.week_start - 7d`; if `last_completed_week == prev_monday` then `current_weeks += 1`, else `current_weeks = 1`; `best_weeks = max(best_weeks, current_weeks)`; `last_completed_week = goal.week_start`.
- **Streak multiplier multiplies the completion bonus** (user decision): on completion award a `goal_bonus` event of `GOAL_COMPLETION_BONUS`, then a separate `streak` event of `round(GOAL_COMPLETION_BONUS * (multiplier - 1))` where `multiplier = min(STREAK_CAP, 1 + STREAK_STEP * (current_weeks - 1))`. If that is 0 (week-1 streak), add no `streak` event.
- **Weekly goal is UPSERT by (user_id, week_start)** (user decision): editing an `active` goal updates `scope_type`/`scope_ref`/`target_new_cards` and **keeps** `achieved_new_cards`; recomputed status — if `achieved >= new target` it completes (and awards bonus+streak via the one shared completion path). A `completed` goal is **locked**: re-POST → HTTP 409.
- `scope_ref` shapes: book → `{"book_id": "<uuid>"}`; section → `{"section_id": "<uuid>"}`; cardset → `{"card_ids": ["<uuid>", ...]}`.
- Don't touch `pdf_vocabulary/`. The `points_total`/goal mutations use plain ORM writes (same lock-free v1 tradeoff as the grade hot path — document, don't lock).

## Review Focus

- **Grading a new card with no active goal:** still awards base `new_card` points and bumps `points_total`; no goal row touched, no crash. → Task 4.
- **New card out of the goal's scope:** base points awarded, `achieved_new_cards` NOT incremented. → Task 4.
- **Re-grading an already-seen card** (`is_new_introduced=False`): no points, no progress — idempotent per card. → Task 5 (integration).
- **Goal already at/над target, more in-scope new cards graded:** completion bonus + streak fire exactly once (on the active→completed transition); later cards add only base points, no second bonus. → Task 4.
- **Streak restart after a missed week:** a completion whose `prev_monday != last_completed_week` restarts `current_weeks` at 1 (not +1). → Task 3.
- **New week, no goal yet:** `get_current_state` returns `goal=None`, `reminder=True`, and `suggested_target = pace × 7`; last week's goal does not leak in. → Task 3.

---

### Task 1: Config + week boundary helper

**Files:**
- Modify: `api/app/config.py` (add four settings)
- Create: `api/app/gamification/__init__.py` (empty marker)
- Create: `api/app/gamification/week.py`
- Test: `api/tests/test_week.py`

**Interfaces:**
- Produces (settings): `POINTS_PER_NEW_CARD: int = 10`, `GOAL_COMPLETION_BONUS: int = 50`, `STREAK_STEP: float = 0.1`, `STREAK_CAP: float = 2.0`.
- Produces: `def week_start_for(now: datetime, tz_name: str) -> date` — the Monday (a `date`) of the local week containing `now`; raises `ValueError` if `now` is naive. (`d = now.astimezone(ZoneInfo(tz_name)).date(); return d - timedelta(days=d.weekday())`.)

- [ ] **Step 1: Write the failing test** in `api/tests/test_week.py` (pure, no DB):

```python
from datetime import datetime, timezone, date
import pytest
from app.gamification.week import week_start_for

TZ = "Asia/Ho_Chi_Minh"

def test_midweek_maps_to_monday():
    # 2026-12-09 is a Wednesday
    assert week_start_for(datetime(2026, 12, 9, 3, 0, tzinfo=timezone.utc), TZ) == date(2026, 12, 7)

def test_monday_maps_to_itself():
    assert week_start_for(datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc), TZ) == date(2026, 12, 7)

def test_sunday_maps_back_six_days():
    # 2026-12-13 is a Sunday
    assert week_start_for(datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc), TZ) == date(2026, 12, 7)

def test_tz_shifts_the_local_day():
    # 2026-12-06 23:30 UTC is 2026-12-07 06:30 in Asia/Ho_Chi_Minh (UTC+7) -> that week's Monday is Dec 7
    assert week_start_for(datetime(2026, 12, 6, 23, 30, tzinfo=timezone.utc), TZ) == date(2026, 12, 7)

def test_naive_now_raises():
    with pytest.raises(ValueError):
        week_start_for(datetime(2026, 12, 9, 3, 0), TZ)
```

- [ ] **Step 2: Run to verify it fails.** From `api/`: `../.venv/Scripts/python -m pytest tests/test_week.py -v` — FAIL (module missing).
- [ ] **Step 3: Implement** the four settings in `config.py` and `week_start_for` in `app/gamification/week.py`.
- [ ] **Step 4: Run to verify pass.** Same command → PASS.
- [ ] **Step 5: Commit.** Stage only the 4 files. `git commit -m "feat: gamification config + Monday week-start helper"`

---

### Task 2: Scope matching

**Files:**
- Create: `api/app/gamification/scope.py`
- Test: `api/tests/test_scope.py`

**Interfaces:**
- Consumes: `Card`, `Item` from `app.models` (Card.item_id → Item.book_id / Item.section_id).
- Produces: `async def card_in_scope(db: AsyncSession, card_id: UUID, scope_type: str, scope_ref: dict) -> bool` —
  - `"book"`: True iff the card's item's `book_id == UUID(scope_ref["book_id"])`.
  - `"section"`: True iff the card's item's `section_id == UUID(scope_ref["section_id"])`.
  - `"cardset"`: True iff `str(card_id) in scope_ref["card_ids"]` (compare as strings).
  - unknown `scope_type` → raise `ValueError`. A card_id with no row → False.
  - Resolve book/section with a single join query (`select Item.book_id/section_id join Card where Card.id == card_id`), not two round-trips.

- [ ] **Step 1: Write the failing test** in `api/tests/test_scope.py`. Seed a `Book`, two `Section`s, `Item`s and `Card`s directly via `db_session` (read `app/models/book.py` / `item.py` for required columns and construct minimal valid rows). Cases:
  - book scope matches a card in that book; different book_id → False.
  - section scope matches a card in that section; a card in another section of the same book → False.
  - cardset scope with the card's id in `card_ids` → True; absent → False.
  - unknown scope_type → `pytest.raises(ValueError)`.
  - a random non-existent card_id → False.

- [ ] **Step 2: Run to verify it fails.** `../.venv/Scripts/python -m pytest tests/test_scope.py -v` — FAIL.
- [ ] **Step 3: Implement** `card_in_scope` in `app/gamification/scope.py`.
- [ ] **Step 4: Run to verify pass.** PASS.
- [ ] **Step 5: Commit.** Stage only the 2 files. `git commit -m "feat: gamification scope matching (book/section/cardset)"`

---

### Task 3: Goal lifecycle + schemas + completion/streak

**Files:**
- Create: `api/app/schemas/gamification.py`
- Create: `api/app/gamification/goals.py`
- Test: `api/tests/test_goals.py`

**Interfaces:**
- Consumes: `week_start_for` (Task 1), config, `WeeklyGoal`/`PointEvent`/`UserStreak`/`User` models.
- Produces (`schemas/gamification.py`):
  - `GoalIn`: `scope_type: Literal["book","section","cardset"]`, `scope_ref: dict`, `target_new_cards: int = Field(ge=1)`.
  - `GoalOut`: `id: UUID, week_start: date, scope_type: str, scope_ref: dict, target_new_cards: int, achieved_new_cards: int, status: str, completed_at: datetime | None`.
  - `StreakOut`: `current_weeks: int, best_weeks: int, active: bool`.
  - `CurrentStateOut`: `week_start: date, goal: GoalOut | None, reminder: bool, suggested_target: int, points_total: int, streak: StreakOut`.
- Produces (`gamification/goals.py`):
  - `async def complete_goal(db, user: User, goal: WeeklyGoal, now: datetime) -> None` — the **one** completion path (no commit): set `status="completed"`, `completed_at=now`; add `PointEvent(type="goal_bonus", points=GOAL_COMPLETION_BONUS)`; get-or-create `UserStreak`; apply the lazy streak rule (Global Constraints); `multiplier = min(STREAK_CAP, 1 + STREAK_STEP*(current_weeks-1))`; `streak_points = round(GOAL_COMPLETION_BONUS*(multiplier-1))`; if `>0` add `PointEvent(type="streak", points=streak_points)`; `user.points_total += GOAL_COMPLETION_BONUS + streak_points`. Every `PointEvent` gets `id=uuid4()`.
  - `async def set_weekly_goal(db, user: User, now: datetime, data: GoalIn) -> GoalOut` (no commit): `ws = week_start_for(now, settings.TZ)`; fetch goal for `(user.id, ws)`. None → insert (`id=uuid4()`, achieved 0, status "active"); then if `achieved >= target` call `complete_goal`. Existing `completed` → `raise HTTPException(409, "goal already completed")`. Existing `active` → update scope/target, keep `achieved_new_cards`; if `achieved >= target` call `complete_goal`. Return `GoalOut`.
  - `async def get_current_state(db, user: User, now: datetime) -> CurrentStateOut` (read-only): `ws = week_start_for(...)`; goal for `(user.id, ws)`; `reminder = goal is None`; `suggested_target = settings.NEW_PER_DAY[user.pace] * 7`; streak from `UserStreak` (default 0/0/None if absent); `active = last_completed_week is not None and last_completed_week >= ws - timedelta(days=7)`.

- [ ] **Step 1: Write the failing tests** in `api/tests/test_goals.py` (use `db_session`; create a `User` row directly — read `app/models/user.py`; pass a fixed tz-aware `now`). Cover:
  - `set_weekly_goal` with no existing goal → inserts active goal, achieved 0.
  - edit an active goal (second `set_weekly_goal` same week) → scope/target updated, `achieved_new_cards` preserved (seed achieved>0 first).
  - edit that drops target `<=` achieved → status "completed", a `goal_bonus` PointEvent exists, `points_total` increased by the bonus.
  - re-`set_weekly_goal` on a completed goal → `HTTPException` 409.
  - `complete_goal` first time → `current_weeks==1`, `best_weeks==1`, `last_completed_week==ws`, no `streak` event (week-1 multiplier 1.0).
  - `complete_goal` consecutive (seed `UserStreak(last_completed_week=ws-7d, current_weeks=1)`) → `current_weeks==2`, and a `streak` PointEvent of `round(BONUS*STREAK_STEP)` exists; `points_total` includes bonus+streak.
  - `complete_goal` with a gap (seed `last_completed_week=ws-14d`) → `current_weeks` restarts at 1.
  - streak cap: seed a high `current_weeks` so `1+STEP*(cw-1) > CAP` → multiplier clamps to `STREAK_CAP`.
  - `get_current_state`: no goal → `reminder True`, `suggested_target == NEW_PER_DAY[pace]*7`, streak zeros/`active False`; with a goal → `reminder False`, goal echoed; `active True` when `last_completed_week == ws` or `== ws-7d`.

- [ ] **Step 2: Run to verify they fail.** `../.venv/Scripts/python -m pytest tests/test_goals.py -v` — FAIL.
- [ ] **Step 3: Implement** `schemas/gamification.py` then `gamification/goals.py` per the Interfaces block. Keep `complete_goal` the single completion path (DRY — `set_weekly_goal` and Task 4 both call it).
- [ ] **Step 4: Run to verify pass.** PASS.
- [ ] **Step 5: Commit.** Stage only the 3 files. `git commit -m "feat: weekly goal lifecycle, completion bonus + streak"`

---

### Task 4: Per-new-card award engine

**Files:**
- Create: `api/app/gamification/service.py`
- Test: `api/tests/test_gamification_service.py`

**Interfaces:**
- Consumes: `week_start_for` (Task 1), `card_in_scope` (Task 2), `complete_goal` (Task 3), config, `PointEvent`/`WeeklyGoal`/`User` models.
- Produces: `async def award_new_card(db: AsyncSession, user: User, card_id: UUID, now: datetime) -> None` (no commit) —
  1. Always: add `PointEvent(id=uuid4(), user_id=user.id, type="new_card", points=POINTS_PER_NEW_CARD, meta={"card_id": str(card_id)})`; `user.points_total += POINTS_PER_NEW_CARD`.
  2. Fetch the active goal for `(user.id, week_start_for(now, settings.TZ))`. If it exists, `status == "active"`, and `await card_in_scope(db, card_id, goal.scope_type, goal.scope_ref)`: `goal.achieved_new_cards += 1`; if `achieved_new_cards >= target_new_cards` → `await complete_goal(db, user, goal, now)`.
  - Never commit. Never award when there is no active in-scope goal beyond the base points.

- [ ] **Step 1: Write the failing tests** in `api/tests/test_gamification_service.py` (seed `User`, and where needed a `Book`/`Section`/`Item`/`Card` and a `WeeklyGoal` via `db_session`; fixed tz-aware `now`). Cover the Review-Focus items this task owns:
  - no active goal → one `new_card` PointEvent, `points_total == POINTS_PER_NEW_CARD`, no goal touched.
  - active goal, card in scope → `achieved_new_cards` incremented by 1.
  - active goal, card out of scope → `achieved_new_cards` unchanged; base points still awarded.
  - award that makes `achieved >= target` → goal `completed`, a `goal_bonus` event present, `points_total == base + bonus (+ streak)`; a second in-scope award afterwards adds only base points and does NOT re-complete or re-bonus.

- [ ] **Step 2: Run to verify they fail.** `../.venv/Scripts/python -m pytest tests/test_gamification_service.py -v` — FAIL.
- [ ] **Step 3: Implement** `award_new_card` in `app/gamification/service.py`.
- [ ] **Step 4: Run to verify pass.** PASS.
- [ ] **Step 5: Commit.** Stage only the 2 files. `git commit -m "feat: award points + goal progress on new-card introduction"`

---

### Task 5: Grade hook + goals API + wiring + integration

**Files:**
- Modify: `api/app/review/grade.py` (call `award_new_card` before the new-card commit)
- Create: `api/app/api/goals.py`
- Modify: `api/app/main.py` (include goals router)
- Test: `api/tests/test_gamification_flow.py`

**Interfaces:**
- Consumes: `award_new_card` (Task 4), `set_weekly_goal`/`get_current_state` (Task 3), `GoalIn`/`GoalOut`/`CurrentStateOut` (Task 3), `get_current_user`/`get_db`.
- Produces (`app/api/goals.py`): `router = APIRouter(prefix="/goals", tags=["goals"])`.
  - `GET /current` → `response_model=CurrentStateOut`: `await get_current_state(db, user, datetime.now(timezone.utc))` (read-only, no commit).
  - `POST ""` → `response_model=GoalOut`: `g = await set_weekly_goal(db, user, datetime.now(timezone.utc), body); await db.commit(); return g`. Live paths: `GET /api/goals/current`, `POST /api/goals`.
- `grade.py` change: in the **new-insert success branch only** (where `is_new_introduced=True`), call `await award_new_card(db, user, card_id, now)` AFTER `db.add(Review(...))` / `_add_log(...)` and BEFORE `await db.commit()`, so points, goal progress, and the Review row commit atomically. The `IntegrityError` fallback branch (`_grade_existing`) awards nothing. Pass the live `user` ORM object (it is not expired on this path — no rollback has occurred). Add a one-line comment that this adds a goal lookup + scope join to the new-card grade path only (new cards are day-capped), accepted for v1.

- [ ] **Step 1: Write the failing integration tests** in `api/tests/test_gamification_flow.py` using the `client` fixture + the `_register(client)` + `_seed(...)` helpers (mirror `tests/test_review_flow.py` for registering a user and seeding a book/section/items/cards and obtaining card ids). Cover:
  - `POST /api/goals` with a book scope + `target_new_cards=2` → 200, goal active; `GET /api/goals/current` echoes it with `achieved==0`, `reminder False`.
  - grade 2 NEW in-scope cards via `POST /api/review/grade` → `GET /api/goals/current` shows `achieved==2`, `status=="completed"`, `points_total == 2*POINTS_PER_NEW_CARD + GOAL_COMPLETION_BONUS`, `streak.current_weeks==1`.
  - grade a NEW card that is out of scope → `points_total` rises by `POINTS_PER_NEW_CARD`, `achieved` unchanged.
  - grade the SAME card again (Good) → `points_total` unchanged, `achieved` unchanged (idempotent per card).
  - `GET /api/goals/current` requires auth → 401 without registering.
  - `POST /api/goals` twice in the week: second edits scope/target, `achieved` preserved; after completion a third `POST` → 409.

- [ ] **Step 2: Run to verify they fail.** `../.venv/Scripts/python -m pytest tests/test_gamification_flow.py -v` — FAIL (router/hook missing).
- [ ] **Step 3: Implement** the `grade.py` hook, `app/api/goals.py`, and the `main.py` wiring (`from app.api.goals import router as goals_router`, `api.include_router(goals_router)`).
- [ ] **Step 4: Run the focused tests, then the full suite.** `../.venv/Scripts/python -m pytest tests/test_gamification_flow.py -v` then `../.venv/Scripts/python -m pytest tests -q` → all green (159 + new).
- [ ] **Step 5: Commit.** Stage only the 4 files. `git commit -m "feat: award on grade + goals API GET /current, POST /api/goals"`

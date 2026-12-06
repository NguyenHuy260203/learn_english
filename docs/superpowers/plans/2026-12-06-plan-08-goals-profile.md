# Weekly-Goal Creation + Profile Implementation Plan (Plan 08)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a learner create/edit their weekly goal (pick scope = book / section / hand-pick cards, pick a target), and view/edit their profile (pace, points, streak) — closing the gamification loop whose backend already exists.

**Architecture:** The backend goal lifecycle is already built (Plan 05): `POST /api/goals` sets/updates the active week's goal, `GET /api/goals/current` returns goal + reminder + suggested_target + points_total + streak, `PATCH /api/me/pace` edits pace. The ONLY new backend surface is a read endpoint that lists the cards inside a Section so the hand-pick scope picker has candidates. Everything else in Plan 08 is frontend: a goal-creation page with a scope picker (book/section from the existing `/catalog`, hand-pick from the new endpoint), a target input pre-filled from `suggested_target` and capped at new-cards-remaining-in-scope, and a light profile/stats page. The read-only `GoalCard` (Plan 06) gains an action link to the create flow.

**Tech Stack:** Backend FastAPI async + SQLAlchemy 2.0 (asyncpg) + Pydantic v2, tests pytest against Postgres. Frontend React 18 + Vite + TS + Tailwind PWA, TanStack Query v5, React Router v6; tests Vitest + RTL + MSW (`http`/`HttpResponse`, `setupServer` from `msw/node`), `onUnhandledRequest:"error"`.

**Spec:** docs/superpowers/specs/2026-12-05-ielts-phrase-trainer-design.md (§2 goals, §4.2–4.7 goal/pace/streak rules, §6 screens: Weekly goal + Profile/stats).

## Global Constraints

- Grouping is data-driven; never hardcode "Unit". Scope selection reads Track → Book → Section from `/api/catalog`; the picker shows `grouping_label` + Section `label`/`title` as the catalog provides them.
- Counting unit is **cards**, not items (spec §4.2, "Pace / goal counting unit"). `target_new_cards` / `achieved_new_cards` / pace daily limits are all in cards.
- Goal scope contract (already enforced by the backend `GoalIn` + `_validate_scope_ref`): `scope_type ∈ {book, section, cardset}`; `scope_ref` = `{book_id}` | `{section_id}` | `{card_ids:[…]}` (UUID strings). `target_new_cards >= 1`. Do not invent new scope shapes.
- Suggested target = `pace × 7`, **capped at new cards remaining in scope** (spec §4.2). The backend returns `suggested_target = pace×7` uncapped (scope isn't known server-side at suggestion time); the create page applies the scope cap client-side.
- Same-origin cookie auth (`credentials:"include"`); no tokens/CORS. Keyboard-first; accessible inputs/labels/buttons.
- Frontend tests mock every request they make (`onUnhandledRequest:"error"`): `/api/me` (onboarded) for `RequireAuth`, plus whichever of `/api/catalog`, `/api/catalog/sections/{id}/items`, `/api/goals/current`, `/api/goals`, `/api/me/pace` the component touches.
- Out of scope (Plan 09): deploy/ops, PWA offline polish, perf hardening (catalog/queue GROUP BY + DISTINCT-ON rewrites), 192/512 PWA icons, `npm audit`, the proxy-headers deploy gate. Do NOT touch FSRS scheduling, the queue, or the importers.

## Review Focus

- **Empty / missing scope data:** a Section with zero cards, or a book/section whose new_count is 0 → the picker must render without crashing and the create page must block submit (target cap = 0 ⇒ no valid goal) with a clear message, not a 422 round-trip. (Task 1 test: section with no cards → empty list; Task 3 test: new-remaining 0 → submit disabled + message.)
- **Target out of range:** target < 1, target > new-remaining-in-scope, non-numeric → the create page clamps/validates client-side before POST; the backend still rejects `< 1` (422) and the page surfaces that without a white screen. (Task 3 tests.)
- **Hand-pick with new vs already-seen cards:** the picker marks which cards are new; selecting only already-seen cards yields a cap of 0 new ⇒ submit blocked. `card_ids` posted must be exactly the checked cards. (Task 4 tests.)
- **Goal already completed this week:** `POST /api/goals` returns 409 when the week's goal is already completed → the create page shows that state, doesn't blank out. (Task 3 test with a 409 handler.)
- **Reminder actionability:** when `reminder` is true (new week, no goal), Home's `GoalCard` shows an actionable link to the create flow; when a goal exists it shows an "edit" link. (Task 3 test.)

---

## File Structure

- Backend (Task 1): `api/app/schemas/catalog.py` (add `SectionItemsOut`, `SectionItemNode`, `SectionCardNode`), `api/app/catalog/service.py` (add `list_section_items`), `api/app/api/catalog.py` (add the route); test `api/tests/test_section_items.py`.
- Frontend hooks/types (Task 2): `web/src/api/hooks.ts` (add `useSetGoal`, `useSectionItems`), `web/src/api/types.ts` (add `SectionItemsOut`, `GoalInput`); test `web/src/api/hooks.test.tsx` (extend).
- Goal create page (Task 3): `web/src/pages/GoalCreate.tsx`, modify `web/src/router.tsx`, modify `web/src/components/GoalCard.tsx` (add action link); test `web/src/pages/GoalCreate.test.tsx`.
- Hand-pick picker (Task 4): `web/src/components/CardsetPicker.tsx` (consumed by GoalCreate); test `web/src/components/CardsetPicker.test.tsx`.
- Profile page (Task 5): `web/src/pages/Profile.tsx`, modify `web/src/router.tsx`, add a link from `web/src/pages/Home.tsx`; test `web/src/pages/Profile.test.tsx`.

---

## Task 1: Backend — list the cards in a Section (hand-pick candidates)

**Files:**
- Modify: `api/app/schemas/catalog.py`
- Modify: `api/app/catalog/service.py`
- Modify: `api/app/api/catalog.py`
- Test: `api/tests/test_section_items.py`

**Interfaces:**
- Consumes: `Section`, `Item`, `Card`, `Review` models; the existing `/catalog` router (prefix `/catalog`, router-level `Depends(get_current_user)`).
- Produces: `GET /api/catalog/sections/{section_id}/items` → `SectionItemsOut`.
  - `SectionItemsOut { section_id: UUID, items: SectionItemNode[] }`
  - `SectionItemNode { item_id: UUID, order: int, kind: str, term: str, cards: SectionCardNode[] }`
  - `SectionCardNode { card_id: UUID, template: str, order: int, is_new: bool }` — `is_new` = this user has no `Review` row for the card (same definition as catalog "new").
  - Ordered `Item.order` then `Card.order`. Unknown `section_id` → 200 with `items: []` (a missing section is an empty list, not 404 — the picker handles empty gracefully; matches catalog's "sections with no cards still appear").

- [ ] **Step 1: Write the failing test** `api/tests/test_section_items.py` (use the existing `client` + `_register(client)` harness; seed a Book→Section→Items→Cards via the existing importer or a minimal fixture, and a `Review` row for one card of the registered user):
```python
# test_lists_items_and_cards_ordered: GET returns items in Item.order, each with cards in Card.order.
# test_is_new_reflects_user_reviews: the card with a Review for THIS user → is_new False; others True.
# test_is_new_is_per_user: a Review belonging to ANOTHER user does not flip is_new for this user.
# test_unknown_section_returns_empty: GET a random UUID → 200, items == [].
# test_requires_auth: unauthenticated GET → 401.
```
- [ ] **Step 2: Run, verify fail.** `cd api && ../.venv/Scripts/python -m pytest tests/test_section_items.py -q` → FAIL (route missing).
- [ ] **Step 3: Implement** `list_section_items(db, user, section_id) -> SectionItemsOut` in `service.py` (one query joining Item→Card with an outerjoin to Review on `(Card.id, user.id)`, grouped in Python like `build_catalog`), the three schema classes, and the route `@router.get("/sections/{section_id}/items", response_model=SectionItemsOut)` on the catalog router.
- [ ] **Step 4: Run, verify pass**, then the whole backend suite: `cd api && ../.venv/Scripts/python -m pytest -q` → green.
- [ ] **Step 5: Commit** `git add api/app/schemas/catalog.py api/app/catalog/service.py api/app/api/catalog.py api/tests/test_section_items.py` → `feat(api): list section cards with per-user is_new for cardset picker`.

---

## Task 2: Frontend — goal + section-items hooks

**Files:**
- Modify: `web/src/api/hooks.ts`
- Modify: `web/src/api/types.ts`
- Test: `web/src/api/hooks.test.tsx` (extend the existing file)

**Interfaces:**
- Consumes: `apiFetch`, the `CurrentStateOut` type, the new `SectionItemsOut` endpoint.
- Produces:
  - `types.ts`: `SectionItemsOut`, `SectionItemNode`, `SectionCardNode` (mirror Task 1 exactly); `GoalInput { scope_type: "book"|"section"|"cardset"; scope_ref: Record<string,unknown>; target_new_cards: number }`.
  - `useSetGoal()` — `useMutation` POST `/api/goals` with a `GoalInput` body → `GoalOut`; `onSuccess` invalidates `["goal","current"]` (and may invalidate `["catalog"]`). Uses the context QueryClient (like `usePaceMutation`), so tests with their own client work.
  - `useSectionItems(sectionId: string | null)` — `useQuery` key `["section-items", sectionId]`, `enabled: !!sectionId`, `queryFn` GET `/api/catalog/sections/${sectionId}/items`. No special staleTime (default) — the picker wants current `is_new`.

- [ ] **Step 1: Write failing tests** in `hooks.test.tsx` (MSW + `renderHook`/a tiny harness, following the existing hook tests' pattern):
```tsx
// useSetGoal posts the GoalInput body (handler asserts scope_type + scope_ref + target_new_cards) and returns GoalOut.
// useSetGoal success invalidates ["goal","current"] (spy the QueryClient or assert a refetch).
// useSectionItems(null) is disabled (no request fires).
// useSectionItems(id) GETs /api/catalog/sections/{id}/items and returns the parsed body.
```
- [ ] **Step 2: Run, verify fail.** `cd web && npm test src/api/hooks` → FAIL.
- [ ] **Step 3: Implement** the two hooks + the types.
- [ ] **Step 4: Run, verify pass**, then `cd web && npm test && npm run build` → green.
- [ ] **Step 5: Commit** `git add web/src/api/hooks.ts web/src/api/types.ts web/src/api/hooks.test.tsx` → `feat(web): useSetGoal + useSectionItems hooks`.

---

## Task 3: Frontend — goal-creation page (book/section scope + target)

**Files:**
- Create: `web/src/pages/GoalCreate.tsx`
- Modify: `web/src/router.tsx` (add `/goal` → `<RequireAuth><GoalCreate/></RequireAuth>`)
- Modify: `web/src/components/GoalCard.tsx` (reminder → link to `/goal`; existing goal → "Sửa mục tiêu" link to `/goal`)
- Test: `web/src/pages/GoalCreate.test.tsx`

**Interfaces:**
- Consumes: `useCatalog`, `useGoalCurrent` (for `suggested_target` + whether a goal exists), `useSetGoal` (Task 2); `CardsetPicker` from Task 4 is wired here but its "hand-pick" branch is Task 4's deliverable — in Task 3 implement the **book** and **section** scope branches and leave a typed seam for the cardset branch.
- Produces: the `/goal` page. Flow: choose `scope_type` (radio: book / section / hand-pick); for **book** pick a Book from the catalog, for **section** pick a Section; show new-remaining-in-scope (from the catalog node's `new_count`); target input pre-filled with `min(suggested_target, newRemaining)`, clamped to `[1, newRemaining]`; disable submit when `newRemaining === 0` (show "Phạm vi này không còn thẻ mới"). Submit → `useSetGoal.mutate({scope_type, scope_ref, target_new_cards})` → on success navigate to `/`. A 409 ("goal already completed") → show a notice and a link Home. Loading/error states (no white screen).

- [ ] **Step 1: Write failing tests** `GoalCreate.test.tsx` (`renderRoute("/goal")`, MSW mocks `/api/me` onboarded + `/api/catalog` + `/api/goals/current` + `/api/goals`):
```tsx
// renders scope choices; selecting a book shows its new_count and pre-fills target = min(suggested, newRemaining).
// editing target above newRemaining clamps to newRemaining; below 1 clamps/blocks.
// submit posts {scope_type:"book", scope_ref:{book_id}, target_new_cards} (handler asserts) then navigates to "/".
// a section scope posts scope_ref:{section_id}.
// newRemaining 0 → submit disabled + message.
// POST returning 409 → shows the "already completed" notice, no crash.
// GoalCard: reminder state renders a link to /goal; existing-goal state renders an edit link to /goal.
```
- [ ] **Step 2: Run, verify fail.** `cd web && npm test src/pages/GoalCreate` → FAIL.
- [ ] **Step 3: Implement** `GoalCreate.tsx` (book/section branches + target logic), wire the route, add the `GoalCard` links. Leave the cardset radio present but its picker body delegated to `CardsetPicker` (Task 4).
- [ ] **Step 4: Run, verify pass**, then `cd web && npm test && npm run build` → green.
- [ ] **Step 5: Commit** `git add web/src/pages/GoalCreate.tsx web/src/router.tsx web/src/components/GoalCard.tsx web/src/pages/GoalCreate.test.tsx` → `feat(web): weekly-goal creation page (book/section scope + target)`.

---

## Task 4: Frontend — hand-pick cardset picker

**Files:**
- Create: `web/src/components/CardsetPicker.tsx`
- Modify: `web/src/pages/GoalCreate.tsx` (wire the cardset branch to this component)
- Test: `web/src/components/CardsetPicker.test.tsx`

**Interfaces:**
- Consumes: `useCatalog` (to pick which Section to hand-pick from), `useSectionItems` (Task 2), the `SectionItemsOut` type.
- Produces: `CardsetPicker({ onChange })` where `onChange(cardIds: string[], newCount: number)` reports the selected card ids and how many of them are **new** (`is_new`). UI: pick a Section (from the catalog tree), list its items→cards with a checkbox each, marking new vs already-seen (e.g. a "mới" badge); a "select all new" convenience; selecting updates `onChange`. GoalCreate uses `newCount` as the scope cap and posts `scope_type:"cardset", scope_ref:{card_ids}` with `target_new_cards <= newCount`.

- [ ] **Step 1: Write failing tests** `CardsetPicker.test.tsx` (MSW mocks `/api/catalog` + `/api/catalog/sections/{id}/items`):
```tsx
// picking a section loads its cards; new cards show the "mới" marker, seen cards don't.
// checking two cards calls onChange with those two ids and the count of new ones among them.
// "select all new" checks exactly the new cards.
// a section with no cards renders an empty message, onChange([],0).
```
Then in `GoalCreate.test.tsx` add: selecting hand-pick + two new cards → submit posts `scope_type:"cardset"`, `scope_ref:{card_ids:[…]}`, target clamped to the new-count.
- [ ] **Step 2: Run, verify fail.** `cd web && npm test src/components/CardsetPicker` → FAIL.
- [ ] **Step 3: Implement** `CardsetPicker.tsx` and wire GoalCreate's cardset branch (cap = `newCount` from the picker).
- [ ] **Step 4: Run, verify pass**, then `cd web && npm test && npm run build` → green.
- [ ] **Step 5: Commit** `git add web/src/components/CardsetPicker.tsx web/src/pages/GoalCreate.tsx web/src/components/CardsetPicker.test.tsx web/src/pages/GoalCreate.test.tsx` → `feat(web): hand-pick cardset scope for weekly goal`.

---

## Task 5: Frontend — profile/stats page

**Files:**
- Create: `web/src/pages/Profile.tsx`
- Modify: `web/src/router.tsx` (add `/profile` → `<RequireAuth><Profile/></RequireAuth>`)
- Modify: `web/src/pages/Home.tsx` (add a link to `/profile`)
- Test: `web/src/pages/Profile.test.tsx`

**Interfaces:**
- Consumes: `useMe` (pace), `usePaceMutation` (edit pace), `useGoalCurrent` (points_total + streak).
- Produces: the `/profile` page — shows pace with an editable control (the three presets chill/standard/hardcore, same labels as Onboarding), points_total, current/best streak + active flag. Changing pace calls `usePaceMutation.mutate(pace)` and reflects the new pace (optimistic or on success). Loading/error states. A link back to Home.

- [ ] **Step 1: Write failing tests** `Profile.test.tsx` (`renderRoute("/profile")`, MSW mocks `/api/me` onboarded + `/api/goals/current` + `/api/me/pace`):
```tsx
// shows the user's pace, points_total, current/best streak.
// changing pace to "hardcore" PATCHes /api/me/pace (handler asserts body {pace:"hardcore"}) and reflects it.
// loading → placeholder; goal-current error → a message, not a white screen.
```
- [ ] **Step 2: Run, verify fail.** `cd web && npm test src/pages/Profile` → FAIL.
- [ ] **Step 3: Implement** `Profile.tsx`, wire the route, add the Home link.
- [ ] **Step 4: Run, verify pass**, then `cd web && npm test && npm run build` → green.
- [ ] **Step 5: Commit** `git add web/src/pages/Profile.tsx web/src/router.tsx web/src/pages/Home.tsx web/src/pages/Profile.test.tsx` → `feat(web): profile/stats page (editable pace, points, streak)`.

---

## Notes for the executor

- **The backend goal engine is done — do not reimplement it.** `set_weekly_goal` handles create-vs-update-vs-409-completed, validates `scope_ref`, and auto-completes if `achieved >= target`; `award_new_card` increments `achieved_new_cards` on the grade path when a new card is in scope; `complete_goal` handles bonus + streak. Plan 08 only drives these through the UI, plus the one new read endpoint (Task 1).
- **Scope cap** lives on the client: book/section use the catalog node's `new_count`; cardset uses the picker's new-count. The server does not cap `suggested_target`.
- **Dependencies between tasks:** T1→T2 (endpoint→hook), T2→T3,T4 (hooks→pages), T3↔T4 (GoalCreate hosts the cardset branch; T3 ships the seam, T4 fills it), T2→T5. T5 is independent of T3/T4 and can run any time after T2.
- **No new models or migrations** — all tables (`WeeklyGoal`, `PointEvent`, `UserStreak`) exist from Plan 05. Task 1 adds no columns.

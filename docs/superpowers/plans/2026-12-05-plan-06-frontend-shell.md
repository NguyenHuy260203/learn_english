# Plan 06 — Frontend Shell (SPA scaffold + auth + onboarding + Home) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the React/Vite/TS/Tailwind PWA to the point a learner can register, log in, complete onboarding (pick pace), and land on a Home screen showing the global due-today count, a Track→Book→Section browse tree with per-section due/new badges, and a read-only weekly-goal card — plus the one backend endpoint that tree needs.

**Architecture:** Same-origin SPA in `web/`, calling the existing FastAPI under `/api/*` (session cookie, SameSite=Lax — no CORS, no tokens). Data layer is a thin typed `fetch` wrapper + TanStack Query hooks; routing via React Router with auth/onboarding guards. The Home browse tree is backed by a new `GET /api/catalog` endpoint (per-user due/new aggregation). The review session, dictionary popover, weekly-goal creation, and profile are **out of scope** (Plan 07); their routes exist only as placeholders so links resolve.

**Tech Stack:** React 18, Vite, TypeScript, Tailwind CSS, `vite-plugin-pwa`, React Router, TanStack Query; tests with Vitest + React Testing Library + MSW (component tests against a mocked `/api`). Backend task uses the existing pytest harness (`db_session`, `client`, `_register`).

**Spec:** `docs/superpowers/specs/2026-12-05-ielts-phrase-trainer-design.md` (§6 locked decisions, §10 screens & flows). This plan implements the **shell** half of §10 (auth, onboarding, Home); the review-session/goal-creation/profile half is Plan 07.

## Global Constraints

- **Stack is locked** (spec §4): React + Vite + TypeScript + Tailwind, PWA, keyboard-first. Do not substitute frameworks.
- **Same-origin, cookie auth:** the browser calls relative `/api/...`; the session is a `SameSite=Lax` cookie set by the API. Every request uses `credentials: "include"`. Never store or send a token; there is no CORS layer to satisfy.
- **`grouping_label` drives wording, never hardcode "Unit"** (spec §7 notes): a book's label is `"Unit"`, `"Part"`, `"Lesson"`, or `null`. Section display text comes from `Section.label`/`Section.title` as imported.
- **Timezone is server-side** (Asia/Ho_Chi_Minh, Monday weeks): the frontend only displays dates/counts the API returns; it computes no week boundaries itself.
- **No new backend infra** (spec §4): the catalog endpoint is a plain read query, no cache/Redis.
- **Pace keys are exactly** `chill | standard | hardcore` (matches `PaceIn`/`settings.NEW_PER_DAY`).
- **Tests:** frontend = Vitest + RTL + MSW, no real network; backend = pytest, run from `api/` with `../.venv/Scripts/python -m pytest`.
- **Git hygiene:** frontend lives under `web/`; backend additions under `api/app/`. Stage only the task's own files — never `git add -A` (keeps the `pdf_vocabulary` gitlink untouched). Never commit secrets.

## API contract (already live, consumed by this plan)

All under `/api`. Auth is the session cookie; protected endpoints 401 without it.

- `POST /auth/register` `{email, password(min8)}` → 201 `UserOut`; 409 if email taken; 429 if rate-limited. Sets session cookie.
- `POST /auth/login` `{email, password}` → 200 `UserOut`; 401 invalid; 429 rate-limited. Sets cookie.
- `POST /auth/logout` → 204. Clears cookie.
- `GET /me` → `UserOut` `{id, email, pace, onboarded}`; 401 if no session.
- `PATCH /me/pace` `{pace}` → `UserOut` (also sets `onboarded=true`).
- `GET /review/counts` → `{due_now, new_remaining_today, learning}`.
- `GET /review/queue?book=&section=&limit=` → `QueueOut` (Plan 07 uses the cards; this plan does not).
- `GET /dictionary/lookup?q=` → `LookupOut` (Plan 07).
- `GET /goals/current` → `CurrentStateOut` `{week_start, goal: GoalOut|null, reminder, suggested_target, points_total, streak:{current_weeks,best_weeks,active}}`.
- `POST /goals` (Plan 07).
- **NEW in this plan:** `GET /api/catalog` → `CatalogOut` (Task 1).

## Review Focus

Shell failure modes the spec implies but a happy-path test would miss — each pinned to the task that owns it:

- **401 on a protected fetch** (cookie expired/absent) must route to `/login`, never white-screen. → Task 5 (guard test: `useMe` 401 → redirect).
- **429 rate-limit on register/login** must show a distinct "too many attempts" message, not a generic failure. → Task 4.
- **Empty / zero-count catalog** (no books, or a book with 0 due and 0 new) renders the tree with `0` badges and no crash/NaN. → Task 6.
- **`grouping_label: null` (flat book)** renders section wording from data with no literal "undefined"/"null". → Task 6.
- **Un-onboarded user deep-links to `/`** → guard sends them to `/onboarding`; an onboarded user hitting `/onboarding` → `/`. → Task 5.

## File Structure

**Backend (Task 1):**
- `api/app/schemas/catalog.py` — response models.
- `api/app/catalog/service.py` — `build_catalog(db, user, now)` aggregation.
- `api/app/api/catalog.py` — `GET /catalog` router (auth-gated).
- `api/app/main.py` — include the router.
- `api/tests/test_catalog.py` — tests.

**Frontend (`web/`, Tasks 2–6):**
- Tooling: `package.json`, `vite.config.ts`, `vitest.config.ts`, `tsconfig*.json`, `index.html`, `tailwind.config.js`, `postcss.config.js`, `public/` (PWA icons/manifest via plugin).
- `src/main.tsx`, `src/App.tsx`, `src/index.css`, `src/router.tsx`.
- `src/test/setup.ts`, `src/test/server.ts` (MSW), `src/test/utils.tsx` (render-with-providers helper).
- `src/api/client.ts`, `src/api/types.ts`, `src/api/queryClient.ts`, `src/api/hooks.ts`.
- `src/auth/RequireAuth.tsx`.
- `src/pages/Login.tsx`, `src/pages/Register.tsx`, `src/pages/Onboarding.tsx`, `src/pages/Home.tsx`, `src/pages/ReviewPlaceholder.tsx`.
- `src/components/DueTodayCard.tsx`, `src/components/BrowseTree.tsx`, `src/components/GoalCard.tsx`.
- `*.test.tsx` colocated with each unit.

---

## Task 1: Backend — `GET /api/catalog` (per-user browse tree)

Backend read endpoint aggregating the Track→Book→Section tree with per-user due/new counts. Independent of the frontend; ships with its own pytest coverage.

**Files:**
- Create: `api/app/schemas/catalog.py`
- Create: `api/app/catalog/service.py`
- Create: `api/app/catalog/__init__.py`
- Create: `api/app/api/catalog.py`
- Modify: `api/app/main.py` (add `catalog_router` to the `/api` router)
- Test: `api/tests/test_catalog.py`

**Interfaces:**
- Consumes: `Book`, `Section` (`app/models/book.py`), `Card`, `Item` (`app/models/item.py`), `Review` (`app/models/review.py`), `get_current_user`, `get_db` (`app/api/deps.py`).
- Produces: `GET /api/catalog` → `CatalogOut`. Counts semantics (per current user, `now = datetime.now(timezone.utc)`):
  - a section's `due_count` = number of this section's **cards** that have a `Review` row for the user with `due <= now`;
  - a section's `new_count` = number of this section's **cards** with **no** `Review` row for the user (unseen pool — **not** capped by the daily new budget; the budget is a separate global number already on `/review/counts`);
  - a book's `due_count`/`new_count` = sums over its sections.
  - Tree ordered by `Book.order`, then `Section.order`. Tracks ordered by first appearance of `Book.order` (collocation before sentence in seed data, but derive from order, don't hardcode).

- [ ] **Step 1: Write failing tests** in `api/tests/test_catalog.py`

```python
# test_catalog_requires_auth: GET /api/catalog with no session -> 401
# test_catalog_empty: fresh DB (no books) -> 200, {"tracks": []}
# test_catalog_counts_due_and_new:
#   seed one Book(track="collocation", grouping_label="Unit", order=0) with
#   one Section(order=0, label="Unit 1", title="...") holding 3 Items x (give
#   each Item 1 Card for simplicity, or 2 — assert on card counts either way).
#   For the registered user, insert Review rows: one card due in the past
#   (due <= now), one card due in the future; leave the rest with no Review.
#   Assert: section.due_count == (cards with past-due Review),
#           section.new_count == (cards with no Review row),
#           a future-due card counts as neither due nor new,
#           book.due_count/new_count == the section sums,
#           grouping_label == "Unit", book.track == "collocation",
#           sections ordered by order.
# test_catalog_per_user_isolation:
#   register user A, seed reviews for A; register user B (second client/session);
#   B's /api/catalog shows new_count = all cards, due_count = 0 (A's reviews
#   must not leak into B's counts).
# test_catalog_grouping_label_null:
#   a Book with grouping_label=None serializes as null, no crash.
```

Use the existing harness: `_register(client)` for the session cookie, `db_session` to seed. For the isolation test, register a second user on a second client (follow the pattern already in `test_review*.py` / `test_goals*.py` for multi-user sessions).

- [ ] **Step 2: Run tests, verify they fail** — `cd api && ../.venv/Scripts/python -m pytest tests/test_catalog.py -v` → FAIL (module/route missing).

- [ ] **Step 3: Define schemas** in `api/app/schemas/catalog.py`

```python
class SectionNode(BaseModel):
    id: UUID; order: int; label: str; title: str
    due_count: int; new_count: int
class BookNode(BaseModel):
    slug: str; title: str; track: str
    grouping_label: str | None; order: int
    due_count: int; new_count: int
    sections: list[SectionNode]
class TrackNode(BaseModel):
    track: str; books: list[BookNode]
class CatalogOut(BaseModel):
    tracks: list[TrackNode]
```

- [ ] **Step 4: Implement** `async def build_catalog(db, user, now) -> CatalogOut` in `api/app/catalog/service.py`

Single aggregation: `select(Card.id, Section..., Book..., Review.due)` joining `Card→Item→Section→Book` and **LEFT OUTER JOIN** `Review` on `(Review.card_id == Card.id, Review.user_id == user.id)`; classify each card row (due if `Review.due is not None and due <= now`; new if `Review.due is None`; otherwise neither), tally per section, then assemble the ordered Track→Book→Section tree in Python. One query over a small bounded set (~68 sections, ~2 cards each). Mirror the join shape in `app/review/queue.py` so semantics match. Then a thin router in `api/app/api/catalog.py`:

```python
router = APIRouter(prefix="/catalog", tags=["catalog"],
                   dependencies=[Depends(get_current_user)])
@router.get("", response_model=CatalogOut)
async def get_catalog(user=Depends(get_current_user), db=Depends(get_db)) -> CatalogOut:
    return await build_catalog(db, user, datetime.now(timezone.utc))
```
Register it in `main.py` next to the other routers.

- [ ] **Step 5: Run tests, verify they pass**, then the whole backend suite — `cd api && ../.venv/Scripts/python -m pytest -q` → all green (no regression).

- [ ] **Step 6: Commit**

```bash
git add api/app/schemas/catalog.py api/app/catalog/__init__.py api/app/catalog/service.py api/app/api/catalog.py api/app/main.py api/tests/test_catalog.py
git commit -m "feat: GET /api/catalog browse tree with per-user due/new counts"
```

---

## Task 2: Frontend scaffold + tooling

Create the `web/` project and its test harness; everything after builds on this. Deliverable: `npm test` and `npm run build` both pass on a trivial smoke test.

**Files:** `web/package.json`, `web/vite.config.ts`, `web/vitest.config.ts` (or `test` block in vite config), `web/tsconfig.json`, `web/tsconfig.node.json`, `web/index.html`, `web/tailwind.config.js`, `web/postcss.config.js`, `web/src/main.tsx`, `web/src/App.tsx`, `web/src/index.css`, `web/src/test/setup.ts`, `web/src/test/server.ts`, `web/src/test/utils.tsx`, `web/src/App.test.tsx`, `web/.gitignore` (node_modules, dist).

**Interfaces:**
- Produces: `src/test/server.ts` exporting an MSW `server` (Node) with a mutable handler set (`server.use(...)` per test); `src/test/setup.ts` wiring `beforeAll/afterEach/afterAll` + `@testing-library/jest-dom`; `src/test/utils.tsx` exporting `renderWithProviders(ui, {route?})` that wraps in a fresh `QueryClientProvider` + `MemoryRouter`. Later tasks add route providers here.
- Vite dev server proxies `/api` → `http://localhost:8000` (so `npm run dev` talks to the real API). PWA via `vite-plugin-pwa` (`registerType: "autoUpdate"`, minimal manifest: name "IELTS Phrase Trainer", theme/background colors, one maskable icon — a generated placeholder is fine).

- [ ] **Step 1: Write the failing smoke test** `web/src/App.test.tsx`

```tsx
// renders App and finds the app name heading
test("App renders its name", () => {
  renderWithProviders(<App />);
  expect(screen.getByRole("heading", { name: /IELTS Phrase Trainer/i })).toBeInTheDocument();
});
```

- [ ] **Step 2: Scaffold the project** — initialize Vite React-TS, install deps (`react-router-dom`, `@tanstack/react-query`, `vite-plugin-pwa`; dev: `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`, `msw`, `tailwindcss`, `postcss`, `autoprefixer`). Configure Tailwind (content globs for `index.html` + `src/**`), the `index.css` with the three `@tailwind` directives, Vitest (`environment: "jsdom"`, `globals: true`, `setupFiles: ["./src/test/setup.ts"]`), the MSW node `server`, and `renderWithProviders`. `App.tsx` renders the app name heading (placeholder shell). Add scripts: `dev`, `build` (`tsc -b && vite build`), `test` (`vitest run`), `preview`.

- [ ] **Step 3: Run the smoke test** — `cd web && npm test` → PASS.
- [ ] **Step 4: Verify the production build + typecheck** — `cd web && npm run build` → succeeds with no TS errors.
- [ ] **Step 5: Commit**

```bash
git add web/package.json web/package-lock.json web/vite.config.ts web/vitest.config.ts web/tsconfig.json web/tsconfig.node.json web/index.html web/tailwind.config.js web/postcss.config.js web/.gitignore web/src web/public
git commit -m "chore(web): scaffold Vite+React+TS+Tailwind PWA with Vitest+RTL+MSW"
```

---

## Task 3: API client + types + query hooks

Typed data layer every screen uses. No UI.

**Files:** `web/src/api/client.ts`, `web/src/api/types.ts`, `web/src/api/queryClient.ts`, `web/src/api/hooks.ts`, tests `web/src/api/client.test.ts`, `web/src/api/hooks.test.tsx`.

**Interfaces:**
- Consumes: MSW `server` + `renderWithProviders` (Task 2).
- Produces:
  - `class ApiError extends Error { status: number }` and `async function apiFetch<T>(path, init?): Promise<T>` — prefixes nothing (caller passes `/api/...`), sets `credentials: "include"` and JSON `Content-Type` on bodies, parses JSON, returns `null` for 204, and **throws `ApiError(status, message)` on any non-2xx** (message from the body's `detail` when present).
  - TS types in `types.ts` mirroring the API: `User {id,email,pace,onboarded}`, `Counts {due_now,new_remaining_today,learning}`, `GoalCurrent` (+ `Goal`, `Streak`), `Catalog` (+ `TrackNode,BookNode,SectionNode`), and (for Plan 07, define now) `QueueCard,QueueOut,GradeOut,LookupOut`.
  - Hooks in `hooks.ts`: `useMe()` (query `["me"]`), `useLogin()`, `useRegister()`, `useLogout()` (mutations; invalidate/refetch `["me"]` on success, `useLogout` also clears query cache), `usePaceMutation()` (PATCH `/me/pace`, updates `["me"]`), `useCatalog()` (`["catalog"]`), `useCounts()` (`["counts"]`), `useGoalCurrent()` (`["goal","current"]`). `queryClient.ts` exports the shared `QueryClient` (sane defaults: `retry: false`, `refetchOnWindowFocus: false`).

- [ ] **Step 1: Write failing tests**

```ts
// client.test.ts (MSW):
//  - apiFetch returns parsed JSON on 200
//  - apiFetch returns null on 204
//  - apiFetch throws ApiError with .status=401 on a 401 body {detail:"..."}
//  - apiFetch throws ApiError with .status=429 on 429
//  - a POST body is JSON-encoded with Content-Type application/json
// hooks.test.tsx (renderWithProviders + a probe component):
//  - useMe resolves to the mocked /api/me user
//  - useMe surfaces error with status 401 when /api/me returns 401
//  - useLogin posts credentials and, on success, useMe reflects the logged-in user
```

- [ ] **Step 2: Run, verify fail** — `cd web && npm test src/api` → FAIL.
- [ ] **Step 3: Implement** `client.ts`, `types.ts`, `queryClient.ts`, `hooks.ts` per the Interfaces.
- [ ] **Step 4: Run, verify pass** — `cd web && npm test src/api` → PASS.
- [ ] **Step 5: Commit**

```bash
git add web/src/api
git commit -m "feat(web): typed api client, models, and TanStack Query hooks"
```

---

## Task 4: Auth pages + router skeleton

Login/Register screens and the route table (with placeholder routes so links resolve).

**Files:** `web/src/router.tsx`, `web/src/pages/Login.tsx`, `web/src/pages/Register.tsx`, `web/src/pages/ReviewPlaceholder.tsx`, modify `web/src/App.tsx` (mount `RouterProvider`), modify `web/src/test/utils.tsx` if a router-aware render is needed; tests `Login.test.tsx`, `Register.test.tsx`.

**Interfaces:**
- Consumes: `useLogin`, `useRegister`, `ApiError` (Task 3).
- Produces: route table — `/login`, `/register`, `/` (Home, guarded — Task 5/6 fill it), `/onboarding` (guarded — Task 5), `/review` (`ReviewPlaceholder`, guarded, renders "Review session — coming soon" so Home links resolve in Plan 06). Uses `react-router-dom` `createBrowserRouter`/`RouterProvider`; tests drive routes via `createMemoryRouter` or the render helper.

Behaviors:
- **Login:** email + password fields; submit → `useLogin`; success → `navigate("/")`; on `ApiError` show `status===401` → "Email hoặc mật khẩu không đúng", `status===429` → "Quá nhiều lần thử, vui lòng đợi một lát", else a generic message. Link to `/register`.
- **Register:** email + password (client-validate `min 8`); submit → `useRegister`; success → `navigate("/")` (guard then routes to onboarding); `409` → "Email đã được đăng ký", `429` → rate-limit message. Link to `/login`.
- Keyboard-first: real `<form>` with a submit button so Enter submits; labeled inputs.

- [ ] **Step 1: Write failing tests**

```tsx
// Login.test.tsx (MSW + render at /login):
//  - submitting valid creds (mock 200) navigates to Home ("/")
//  - mock 401 shows the invalid-credentials message, stays on /login
//  - mock 429 shows the rate-limit message
// Register.test.tsx:
//  - password < 8 chars shows a validation message, does not call the API
//  - mock 409 shows "đã được đăng ký"
//  - success (201) navigates away from /register
```

- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** router + Login + Register + ReviewPlaceholder; mount the router in `App.tsx`.
- [ ] **Step 4: Run, verify pass** (`npm test src/pages/Login src/pages/Register`).
- [ ] **Step 5: Commit**

```bash
git add web/src/router.tsx web/src/pages/Login.tsx web/src/pages/Register.tsx web/src/pages/ReviewPlaceholder.tsx web/src/App.tsx web/src/test/utils.tsx
git commit -m "feat(web): login/register pages and router skeleton"
```

---

## Task 5: Auth guard + onboarding

Gate protected routes on session + onboarding state; onboarding picks pace.

**Files:** `web/src/auth/RequireAuth.tsx`, `web/src/pages/Onboarding.tsx`, modify `web/src/router.tsx` (wrap `/`, `/onboarding`, `/review` in the guard), tests `RequireAuth.test.tsx`, `Onboarding.test.tsx`.

**Interfaces:**
- Consumes: `useMe`, `usePaceMutation`, `ApiError` (Task 3); route paths (Task 4).
- Produces: `<RequireAuth>` wrapper. Logic from `useMe()`: while loading → a spinner/placeholder; on error (incl. `ApiError 401`) → `<Navigate to="/login" replace>`; on success with `onboarded===false` and not already at `/onboarding` → `<Navigate to="/onboarding" replace>`; on success with `onboarded===true` at `/onboarding` → `<Navigate to="/" replace>`; else render children. (Guard reads `useMe`; `/onboarding` is itself behind the guard but allowed through for an un-onboarded user — implement so onboarding renders when `onboarded===false`.)

Behaviors — **Onboarding:** three pace choices `chill | standard | hardcore` with static Vietnamese copy and an approximate per-day hint (chill ≈ 5, standard ≈ 10, hardcore ≈ 20 thẻ mới/ngày — display-only copy, server owns the real numbers); selecting → `usePaceMutation` → on success `navigate("/")`. Keyboard-first: options are focusable radio-like buttons, Enter/Space selects.

- [ ] **Step 1: Write failing tests**

```tsx
// RequireAuth.test.tsx:
//  - /me 401 -> renders Login (redirected), not the protected child
//  - /me ok, onboarded=false, at "/" -> redirected to Onboarding
//  - /me ok, onboarded=true -> renders the protected child
//  - /me ok, onboarded=true, at "/onboarding" -> redirected to "/"
// Onboarding.test.tsx:
//  - picking "standard" PATCHes /me/pace (MSW asserts body {pace:"standard"})
//    and navigates to "/"
```

- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** `RequireAuth`, `Onboarding`; wrap the protected routes.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit**

```bash
git add web/src/auth/RequireAuth.tsx web/src/pages/Onboarding.tsx web/src/router.tsx
git commit -m "feat(web): auth guard + onboarding (pick pace)"
```

---

## Task 6: Home screen

The shell's destination: due-today CTA, browse tree, read-only weekly-goal card.

**Files:** `web/src/pages/Home.tsx`, `web/src/components/DueTodayCard.tsx`, `web/src/components/BrowseTree.tsx`, `web/src/components/GoalCard.tsx`, modify `web/src/router.tsx` (Home at `/`), tests colocated.

**Interfaces:**
- Consumes: `useCounts`, `useCatalog`, `useGoalCurrent`, `useLogout` (Task 3); `/review` route (Task 4).
- Produces: the `/` page. Components:
  - **DueTodayCard** — from `useCounts`: a prominent "Ôn N thẻ đến hạn hôm nay" linking to `/review` (mixed, no scope); also shows `new_remaining_today`. If `due_now===0` show a calm empty state.
  - **BrowseTree** — from `useCatalog`: Track → Book → Section. Book header uses `grouping_label` for wording when present (e.g. heading the section list), falling back gracefully when `null`; each Section row shows `label`/`title` plus **due** and **new** badges (`due_count`, `new_count`), and links to `/review?book=<slug>&section=<id>`. Zero counts render as `0`, never blank/NaN. Empty catalog (`tracks: []`) → a friendly "chưa có sách" state.
  - **GoalCard** — from `useGoalCurrent`: if `reminder` true (and no `goal`) show the "đặt mục tiêu tuần" reminder banner (CTA target `/goals` placeholder or disabled note — goal creation is Plan 07, so this is a non-functional prompt this plan); if `goal` present show `achieved_new_cards`/`target_new_cards` progress; always show `points_total` and streak (`current_weeks`, `best_weeks`, `active`).
  - A header with a logout control (`useLogout` → navigate `/login`).

- [ ] **Step 1: Write failing tests**

```tsx
// Home.test.tsx (MSW mocks /api/me onboarded, /review/counts, /api/catalog, /goals/current):
//  - renders the due-today count from /review/counts with a link to /review
//  - renders a book and its sections with due/new badges from /api/catalog,
//    section link href includes book slug and section id
//  - grouping_label=null book renders without the literal "null"/"undefined"
//  - empty catalog -> empty state, no crash
//  - goal/current with reminder=true, goal=null -> reminder banner shown
//  - goal/current with a goal -> shows achieved/target progress and points_total
```

- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** the three components + Home; mount at `/`.
- [ ] **Step 4: Run, verify pass**, then the full web suite + build — `cd web && npm test && npm run build` → all green.
- [ ] **Step 5: Commit**

```bash
git add web/src/pages/Home.tsx web/src/components/DueTodayCard.tsx web/src/components/BrowseTree.tsx web/src/components/GoalCard.tsx web/src/router.tsx
git commit -m "feat(web): Home — due-today, browse tree, weekly-goal card"
```

---

## Notes for the executor

- **Out of scope (Plan 07):** review session UI (cloze/type-to-recall, grading 1–4, optimistic update), dictionary click-word popover, weekly-goal **creation** form + hand-pick cardset, profile/stats page. `/review` and any `/goals` link are placeholders here.
- **Builder calls already made:** TanStack Query for data; MSW for API mocking; onboarding pace hints are display-only copy (server owns `NEW_PER_DAY`); section `new_count` is the full unseen pool (not budget-capped) since the daily budget is already exposed on `/review/counts`.
- **Deploy** (docker `web` container + nginx `/api` proxy, PWA offline polish, perf) is Plan 08, not here — the Vite dev proxy covers local `npm run dev`.

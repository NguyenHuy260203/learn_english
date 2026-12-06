# Plan 02 — Auth + API Foundation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the FastAPI application with open self-registration, session-cookie auth (Argon2), `/me`, pace onboarding, and lightweight rate-limiting — the API foundation the review/goal endpoints will build on.

**Architecture:** A `create_app()` FastAPI factory mounts all routes under `/api` (same-origin behind the A2 nginx `/api` proxy), adds Starlette `SessionMiddleware` (signed, httpOnly cookie — no Redis, no server-side session table). Passwords are hashed with argon2-cffi. A `get_current_user` dependency reads the session. Rate-limiting is an in-process per-client limiter on the auth endpoints. Builds on Plan 01's models/db/config.

**Tech Stack:** FastAPI (async), Starlette SessionMiddleware, argon2-cffi, SQLAlchemy 2.0 async, Alembic, httpx AsyncClient + ASGITransport for tests, pytest-asyncio.

**Spec:** `docs/superpowers/specs/2026-12-05-ielts-phrase-trainer-design.md`

## Global Constraints

- All routes mounted under the `/api` prefix (same-origin behind nginx `/api` → api:8000). Health at `/api/health`.
- Session = Starlette `SessionMiddleware` signed cookie: `http_only=True`, `same_site="lax"`, `https_only` driven by a setting (False in dev/test), signed with `settings.SECRET_KEY`. Store only `{"user_id": "<uuid str>"}`. NO Redis, NO server-side session table.
- Passwords hashed with **argon2-cffi** (`argon2.PasswordHasher`). Never store or log plaintext; never return a hash in any response.
- **Open self-registration**, no email verification. Email is the login identifier (unique, case-insensitive — store/compare lowercased).
- **Enumeration-safe login:** unknown email and wrong password return the SAME `401` with the same generic message.
- Pace ∈ `{"chill","standard","hardcore"}` (reuse `settings.NEW_PER_DAY` keys as the source of truth).
- DB access via a `get_db` dependency yielding an `AsyncSession`; write endpoints commit. Tests override `get_db` to the rolled-back `db_session` fixture (the Plan 01 conftest uses `join_transaction_mode="create_savepoint"`, so endpoint `commit()` stays inside the test's outer transaction).
- No Redis/Celery/K8s. Rate-limiting is in-process (documented single-process caveat).
- SQLAlchemy 2.0; Alembic for any schema change (this plan adds `User.onboarded` via migration `0002`).

## Review Focus

- **Login wrong-password vs unknown-email:** both must return the identical `401` body (no user enumeration). *(Task 4.)*
- **Duplicate-email register:** second register with an existing email → `409`, creates no second row, sets no session. *(Task 4.)*
- **`/me` with no/invalid session:** returns `401`, never `500` (no unhandled missing-session). *(Task 5.)*
- **Invalid pace value:** `PATCH` pace with a value outside the enum → `422`, stored pace unchanged. *(Task 6.)*
- **Rate limit scope:** after N failed logins from one client → `429`, but a different client/IP is unaffected, and the window resets. *(Task 7.)*

---

### Task 1: App factory, DB dependency, async test client harness

**Files:**
- Create: `api/app/main.py`, `api/app/api/__init__.py`, `api/app/api/deps.py`
- Modify: `api/app/config.py` (add `SECRET_KEY: str` default dev value, `SESSION_HTTPS_ONLY: bool=False`)
- Modify: `api/tests/conftest.py` (add an async `client` fixture)
- Test: `api/tests/test_app.py`

**Interfaces:**
- Produces: `app.main.create_app() -> FastAPI` (adds `SessionMiddleware`, includes routers under `/api`); module-level `app = create_app()`. `app.api.deps.get_db() -> AsyncIterator[AsyncSession]` (yields from `session_factory`). A `GET /api/health` route returning `{"status":"ok"}`.
- Produces test fixture `client`: an `httpx.AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://test")` with `app.dependency_overrides[get_db]` returning the test `db_session`, so all requests share the rolled-back session.

- [ ] **Step 1: Write failing test** — `test_app.py::test_health` asserts `GET /api/health` → 200 `{"status":"ok"}`; `test_db_override_shares_session` inserts a row via the overridden session and reads it back through a throwaway route or a direct query.
- [ ] **Step 2: Run, verify fail** — `pytest api/tests/test_app.py -v` → FAIL (no app).
- [ ] **Step 3: Implement** `create_app`, `get_db`, health route, SECRET_KEY setting, and the `client` fixture with the dependency override. One line: `SessionMiddleware` added in `create_app`.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: fastapi app factory + db dependency + async test client`.

---

### Task 2: Password hashing (argon2)

**Files:**
- Create: `api/app/security.py`
- Test: `api/tests/test_security.py`

**Interfaces:**
- Produces: `hash_password(plain: str) -> str` (argon2), `verify_password(plain: str, hashed: str) -> bool`. Uses a module-level `argon2.PasswordHasher`.

- [ ] **Step 1: Write failing tests** — `test_hash_is_argon2_and_not_plaintext` (hash startswith `$argon2`, `!= plain`), `test_verify_true_for_correct`, `test_verify_false_for_wrong` (wrong password → False, no exception).
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** `security.py` (`verify_password` catches argon2 `VerifyMismatchError` → returns False).
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: argon2 password hashing helpers`.

---

### Task 3: Auth schemas + session helpers

**Files:**
- Create: `api/app/schemas/__init__.py`, `api/app/schemas/auth.py`
- Create: `api/app/api/session.py`
- Test: `api/tests/test_session_helpers.py`

**Interfaces:**
- Produces Pydantic: `RegisterIn(email: EmailStr, password: str)` (password `min_length=8`), `LoginIn(email: EmailStr, password: str)`, `UserOut(id: UUID, email: str, pace: str, onboarded: bool)` (NO password/hash field).
- Produces: `set_session(request, user_id: UUID) -> None` (sets `request.session["user_id"]=str(user_id)`), `clear_session(request) -> None`, `session_user_id(request) -> UUID | None`.

- [ ] **Step 1: Write failing tests** — `test_userout_excludes_secret` (UserOut has no `password_hash` field), `test_register_in_min_password` (password < 8 raises ValidationError), `test_set_then_read_session` / `test_clear_session` using a dummy `request.scope["session"]` dict.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** schemas + session helpers.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: auth schemas + session cookie helpers`.

---

### Task 4: Register / Login / Logout endpoints

**Files:**
- Create: `api/app/api/auth.py`
- Modify: `api/app/models/user.py` (add `onboarded: Mapped[bool]` NOT NULL default False — the first consumer of this column is register)
- Create: `api/alembic/versions/0002_user_onboarded.py` (adds `user.onboarded boolean not null default false`)
- Modify: `api/app/main.py` (include the auth router)
- Test: `api/tests/test_auth.py`

**Interfaces:**
- Consumes: Task 2 hashing, Task 3 schemas + session helpers, Plan 01 `User` model, `get_db`.
- Produces: `User.onboarded` column (+ migration `0002`). Routes (under `/api`): `POST /api/auth/register` (body `RegisterIn` → 201 `UserOut`, creates User with hashed password + lowercased email + `pace="standard"`, `onboarded=False`, sets session), `POST /api/auth/login` (`LoginIn` → 200 `UserOut`, sets session), `POST /api/auth/logout` (→ 204, clears session).
- After adding the migration, confirm Plan 01's `test_migration_parity` still passes (model↔migration empty diff after `upgrade head` through 0002).

- [ ] **Step 1: Write failing tests** (via `client`):
  - `test_register_creates_user_and_session` (201; a second `GET /api/me`-style check deferred to Task 5 — here assert the response `UserOut` + that the DB has exactly one user with an argon2 hash, email lowercased).
  - `test_register_duplicate_email_409` (register same email twice → second is 409; still exactly one user).
  - `test_login_success_sets_session` (register, logout, login → 200 `UserOut`).
  - `test_login_wrong_password_401` and `test_login_unknown_email_401` assert **identical** status AND body.
  - `test_logout_204`.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** the auth router. One line: look up user by `email.lower()`; on any login failure return one shared `HTTPException(401, "Invalid email or password")`.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: register/login/logout endpoints (enumeration-safe)`.

---

### Task 5: Current-user dependency + GET /me

**Files:**
- Create: `api/app/api/users.py`
- Modify: `api/app/api/deps.py` (add `get_current_user`), `api/app/main.py` (include users router)
- Test: `api/tests/test_me.py`

**Interfaces:**
- Consumes: `session_user_id`, `get_db`, `User`.
- Produces: `get_current_user(request, db=Depends(get_db)) -> User` (reads session user_id; if absent or user not found → `HTTPException(401)`); `GET /api/me` → `UserOut` of the current user.

- [ ] **Step 1: Write failing tests** — `test_me_requires_session` (`GET /api/me` with no session → 401, not 500), `test_me_returns_current_user` (register then `GET /api/me` → that user's `UserOut`), `test_me_after_logout_401`.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** `get_current_user` + `/me`.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: current-user dependency + GET /me`.

---

### Task 6: Pace onboarding endpoint

**Files:**
- Modify: `api/app/api/users.py` (add the pace endpoint)
- Test: `api/tests/test_pace.py`

**Interfaces:**
- Consumes: `User.onboarded` (added in Task 4), `get_current_user`, `get_db`.
- Produces: route `PATCH /api/me/pace` body `{"pace": "<chill|standard|hardcore>"}` → 200 `UserOut`, sets `pace` and `onboarded=True`; invalid pace → 422 (validate against `settings.NEW_PER_DAY` keys).

- [ ] **Step 1: Write failing tests** — `test_set_pace_marks_onboarded` (register → onboarded False; `PATCH /api/me/pace {"pace":"hardcore"}` → 200, pace hardcore, onboarded True), `test_invalid_pace_422` (pace unchanged), `test_pace_requires_auth_401`.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** the model column, migration `0002`, and the pace endpoint. Verify `alembic upgrade head` includes 0002 and parity stays empty.
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: pace onboarding endpoint + user.onboarded migration`.

---

### Task 7: Lightweight rate-limiting on auth endpoints

**Files:**
- Create: `api/app/api/ratelimit.py`
- Modify: `api/app/api/auth.py` (apply to register + login)
- Test: `api/tests/test_rate_limit.py`

**Interfaces:**
- Produces: an in-process fixed-window limiter keyed by client IP (`request.client.host`) + route, configurable via settings (`AUTH_RATELIMIT_MAX`, `AUTH_RATELIMIT_WINDOW_SEC`); over the limit → `HTTPException(429)`. Expose a hook/reset so tests can set a low limit and clear state between tests.

- [ ] **Step 1: Write failing tests** — `test_login_rate_limited_after_n` (N+1 rapid failed logins from one client → 429), `test_rate_limit_resets` (after window / reset → allowed again), `test_rate_limit_per_client` (a second client key is unaffected). Use a low configured limit in the test.
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** the limiter; apply to `/api/auth/login` and `/api/auth/register`. One line: document that the in-process counter is per-worker (acceptable v1, no Redis).
- [ ] **Step 4: Run, verify pass.**
- [ ] **Step 5: Commit** — `feat: in-process rate limiting on auth endpoints`.

---

## Acceptance for Plan 02

- Open registration, login, logout, `/me` work end-to-end over the async test client; session is a signed cookie, password is argon2 (never exposed).
- Login is enumeration-safe; duplicate email is 409; `/me` is 401 without a session.
- Pace onboarding sets pace + `onboarded`; invalid pace is 422; `User.onboarded` added via migration `0002` with migration↔model parity intact.
- Auth endpoints are rate-limited (429) per client, window resets.
- Full suite green (Plan 01's 46 + Plan 02's new tests).

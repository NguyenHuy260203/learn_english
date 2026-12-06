# Deploy & Ops Implementation Plan (Plan 09)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the already-built app (Plans 01–08) deployable on one VPS: containerise `web` + `api` + `db` + `backup`, auto-migrate on start, trust the proxy so rate-limiting works behind nginx, add install-grade PWA icons, and wire HTTPS via the host's nginx-proxy.

**Architecture:** Serving topology A2 from the spec. The `web` container (nginx) serves the built SPA and reverse-proxies `/api/*` to `api:8000`, so the browser is same-origin (first-party cookie, no CORS). The `api` container runs `alembic upgrade head` then `uvicorn` with `--proxy-headers`; a one-shot seed loads the two books + Oxford dictionary on first boot. The host's external `nginx-proxy` + `acme-companion` (network `main`) terminate HTTPS to `web` via `VIRTUAL_HOST`/`LETSENCRYPT_HOST`. A `backup` container runs a nightly `pg_dump` with retention. The only application-code change is making the in-process auth rate-limiter key on the real client IP (the X-Forwarded-For gate from Plan 07); everything else is Dockerfiles, nginx, compose and ops scripts.

**Tech Stack:** Docker + docker-compose (compose spec v3.8+); Python 3.12 image (`pip install .` from `api/pyproject.toml`), uvicorn, Alembic; Node 20 build → nginx:alpine for `web`; PostgreSQL 16; `vite-plugin-pwa`. Backend tests pytest against Postgres; frontend Vitest; infra tasks verify by `docker build` / `docker compose config` / `curl`.

**Spec:** docs/superpowers/specs/2026-12-05-ielts-phrase-trainer-design.md (§4 Deploy constraints, §5 serving topology A2 + containers, §10 rate-limiting, §11 FSRS optimiser note).

## Global Constraints

- **Topology is A2 (locked, spec §5):** `web` (nginx static SPA + internal proxy of `/api/*` → `api:8000`), `api` (FastAPI), `db` (Postgres 16), `backup`. Do NOT make `api` serve the SPA; do NOT add CORS — traffic is same-origin through `web`.
- **External network `main` (spec §4):** all public-facing wiring goes through the host's existing `nginx-proxy` + `acme-companion`. `web` declares `VIRTUAL_HOST` + `LETSENCRYPT_HOST`; `api`/`db`/`backup` are never published to the host.
- **Alembic migrates on `api` startup (spec §5):** the entrypoint runs `alembic upgrade head` before `uvicorn`, and must be safe to run on every (re)start.
- **No Redis/Celery/K8s (spec §3).** Rate-limiter stays in-process ⇒ `api` runs a **single uvicorn worker** (counters are per-process; spec §10, ratelimit.py note).
- **Counting/content unchanged:** do NOT touch FSRS scheduling, the queue, importers, or any Plan 01–08 logic except the one rate-limiter IP change in Task 1.
- **Secrets fail closed (already in config.py):** prod sets `SESSION_HTTPS_ONLY=true` and a non-default `SECRET_KEY`; the existing validator rejects https-only with the dev secret. Never commit a real `.env` (only `.env.example`).
- **Timezone `Asia/Ho_Chi_Minh`, week starts Monday** (spec §6) — already in config; the backup cron schedule is expressed in that TZ.

## Review Focus

- **Rate-limit collapses behind the proxy:** without trusted proxy headers every request carries the proxy's IP, so one shared bucket throttles all ~50 users at once (or hides an attacker). Task 1 proves per-forwarded-IP counting; the fix must only honor `X-Forwarded-For` from a trusted peer, never a spoof sent straight to a publicly-reachable `api`.
- **SPA deep-link 404:** reloading `/review`, `/goal` or `/profile` must serve `index.html`, not nginx 404 — the client router owns those paths. Task 4's nginx `try_files` fallback is tested.
- **Migrations skipped or raced on restart:** the entrypoint must apply `alembic upgrade head` before serving and be a no-op when already at head, so a container restart or a second boot neither serves an old schema nor errors. Task 3 verifies a re-run is clean.
- **Seed double-loads or wipes progress:** first-boot seeding must be idempotent UPSERT (Plan 01 guarantees this) and must never run a destructive reset; re-deploy keeps every `Review`. Task 3 runs the seed twice and checks row counts are stable.
- **Backup fills the disk or fails silently:** the nightly dump needs retention (keep N, prune the rest) and a non-zero exit on `pg_dump` failure so it is visibly broken. Task 6 tests the retention prune.

---

## File Structure

- Task 1 (app code): modify `api/app/config.py` (+`TRUSTED_PROXY_HOSTS`), `api/app/main.py` (add `ProxyHeadersMiddleware`); test `api/tests/test_rate_limit.py` (extend).
- Task 2 (PWA): add `web/public/pwa-192x192.png`, `web/public/pwa-512x512.png`, `web/public/apple-touch-icon.png`; modify `web/vite.config.ts` (manifest icons + `includeAssets`).
- Task 3 (api image): create `api/Dockerfile`, `api/entrypoint.sh`, `api/.dockerignore`.
- Task 4 (web image): create `web/Dockerfile`, `web/nginx.conf`, `web/.dockerignore`.
- Task 5 (compose): create `docker-compose.prod.yml`; modify `.env.example`; create `docs/DEPLOY.md`.
- Task 6 (backup): create `ops/backup/Dockerfile`, `ops/backup/backup.sh`, `ops/backup/prune.py`; test `ops/backup/test_prune.py`.

> **Note on infra TDD:** Tasks 1 and 6 carry real unit tests (RED→GREEN). Tasks 2–5 are configuration whose correctness is proven by build/validate/`curl` verification steps, not pytest — each step states the exact command and the output that means it passed.

---

## Task 1: Backend — trust proxy headers so auth rate-limiting keys on the real client IP

Closes the Plan 07 deploy gate. `ratelimit.auth_rate_limit` keys on `request.client.host`; behind nginx that is the proxy's address unless the app honors `X-Forwarded-For` from a trusted peer.

**Files:**
- Modify: `api/app/config.py`
- Modify: `api/app/main.py`
- Test: `api/tests/test_rate_limit.py`

**Interfaces:**
- Consumes: `app.api.ratelimit.check/auth_rate_limit` (keys on `request.client.host`), `app.config.settings`, `app.main.create_app`.
- Produces: `Settings.TRUSTED_PROXY_HOSTS: str` (comma-separated hosts or `"*"`, default `"127.0.0.1"`); `create_app()` wraps the app in uvicorn's `ProxyHeadersMiddleware(trusted_hosts=...)` when the setting is non-empty, so `request.client.host` reflects the leftmost `X-Forwarded-For` from a trusted peer.

- [ ] **Step 1: Write the failing test** in `api/tests/test_rate_limit.py`. Build an app that trusts all proxies, then prove per-forwarded-IP buckets (use the existing `get_db` override pattern from `conftest.app`; `ratelimit.reset()` runs via the autouse fixture):
```python
# test_rate_limit_keys_on_forwarded_ip:
#   monkeypatch settings.TRUSTED_PROXY_HOSTS="*", AUTH_RATELIMIT_MAX=3;
#   build app via create_app() with get_db overridden to db_session;
#   POST /api/auth/login 4x with header X-Forwarded-For "1.1.1.1" -> 4th is 429;
#   a single POST with X-Forwarded-For "2.2.2.2" -> NOT 429 (independent bucket).
# (login body can be a non-existent email; the limiter runs before the 401.)
```
- [ ] **Step 2: Run, verify fail.** `cd api && ../.venv/Scripts/python -m pytest tests/test_rate_limit.py::test_rate_limit_keys_on_forwarded_ip -q` → FAIL (both IPs share one bucket, or XFF ignored).
- [ ] **Step 3: Implement.** Add `TRUSTED_PROXY_HOSTS: str = "127.0.0.1"` to `Settings`. In `create_app`, after constructing `app`, if `settings.TRUSTED_PROXY_HOSTS`, wrap: `from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware` and `app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=[h.strip() for h in settings.TRUSTED_PROXY_HOSTS.split(",") if h.strip()])` (pass `"*"` through as the single trusted host). Keep it outermost so the rewritten client reaches the limiter.
- [ ] **Step 4: Run, verify pass**, then the whole suite: `cd api && ../.venv/Scripts/python -m pytest -q` → green.
- [ ] **Step 5: Commit** `git add api/app/config.py api/app/main.py api/tests/test_rate_limit.py` → `feat(api): trust X-Forwarded-For so auth rate-limiting keys on the real client IP`.

---

## Task 2: Frontend — install-grade PWA icons (192 / 512 / maskable)

The manifest references only `icon.svg`; installers and Lighthouse want raster 192 and 512 icons.

**Files:**
- Create: `web/public/pwa-192x192.png`, `web/public/pwa-512x512.png`, `web/public/apple-touch-icon.png` (180×180)
- Modify: `web/vite.config.ts`

- [ ] **Step 1: Generate the PNGs** from `web/public/icon.svg` at 192, 512 and 180 px (any rasteriser the implementer has — e.g. `sharp`, `rsvg-convert`, or an online export committed as files). The 512 doubles as the `maskable` source (keep the glyph within the safe ~80% center).
- [ ] **Step 2: Update the manifest** in `web/vite.config.ts`: set `includeAssets: ["icon.svg", "apple-touch-icon.png"]` and `manifest.icons` to the SVG (`"any"`) plus `{src:"/pwa-192x192.png",sizes:"192x192",type:"image/png"}`, `{src:"/pwa-512x512.png",sizes:"512x512",type:"image/png"}`, and a `{src:"/pwa-512x512.png",sizes:"512x512",type:"image/png",purpose:"maskable"}` entry.
- [ ] **Step 3: Build and verify.** `cd web && npm run build` → ok, then confirm the generated manifest lists both PNG sizes: `grep -o "pwa-512x512.png" dist/manifest.webmanifest` (and 192) → matches; `ls dist/pwa-192x192.png dist/pwa-512x512.png` → present.
- [ ] **Step 4: Run the suite** `cd web && npm test` → green (no regressions).
- [ ] **Step 5: Commit** `git add web/public/pwa-192x192.png web/public/pwa-512x512.png web/public/apple-touch-icon.png web/vite.config.ts` → `feat(web): install-grade PWA icons (192/512/maskable)`.

---

## Task 3: Backend container — image + migrate-on-start + first-boot seed

**Files:**
- Create: `api/Dockerfile`, `api/entrypoint.sh`, `api/.dockerignore`

**Interfaces:**
- Consumes: `api/pyproject.toml` (`pip install .`), `alembic.ini` + `alembic/` (`alembic upgrade head`, reads `settings.SYNC_DATABASE_URL`), `python -m app.cli import-all <dir>` (idempotent UPSERT seed, Plan 01), `GET /api/health` (liveness).
- Produces: an image whose entrypoint migrates, optionally seeds, then serves `uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips "*" --workers 1`. Seed runs only when `SEED_ON_START=1` (default `0`), reading data from `SEED_DIR` (default `/data`).

- [ ] **Step 1: Write `api/Dockerfile`** — `FROM python:3.12-slim`; install build deps as needed for `asyncpg`/`argon2-cffi`; `COPY api/ /app` (context is repo root, see Task 5) `WORKDIR /app`; `RUN pip install --no-cache-dir .`; copy `entrypoint.sh`, `chmod +x`; `EXPOSE 8000`; `ENTRYPOINT ["./entrypoint.sh"]`. Add `api/.dockerignore` (`tests/`, `__pycache__/`, `*.egg-info/`, `.venv/`).
- [ ] **Step 2: Write `api/entrypoint.sh`** — `set -euo pipefail`; `alembic upgrade head`; `if [ "${SEED_ON_START:-0}" = "1" ]; then python -m app.cli import-all "${SEED_DIR:-/data}"; fi`; `exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips "*" --workers 1`. (The `uvicorn --proxy-headers` flag and Task 1's middleware are belt-and-suspenders; the middleware is what the test pins.)
- [ ] **Step 3: Build and smoke.** `docker build -f api/Dockerfile -t ielts-api:test .` → succeeds. (Full run is exercised by compose in Task 5; no standalone DB here.)
- [ ] **Step 4: Verify idempotency assumptions.** Confirm the seed path is UPSERT-only and migrations are no-ops at head by reading `app/cli.py` + the latest `alembic/versions/*` — rely on the existing `test_import_idempotent.py` / `test_migration_parity.py` (do not duplicate). Note in the commit body that re-deploy preserves `Review`.
- [ ] **Step 5: Commit** `git add api/Dockerfile api/entrypoint.sh api/.dockerignore` → `feat(ops): api image with migrate-on-start and idempotent first-boot seed`.

---

## Task 4: Frontend container — nginx image serving the SPA + proxying /api

**Files:**
- Create: `web/Dockerfile`, `web/nginx.conf`, `web/.dockerignore`

**Interfaces:**
- Consumes: `web` build (`npm ci && npm run build` → `dist/`), the `api` service at `http://api:8000` on network `main`.
- Produces: an nginx image serving `dist/` with SPA fallback and an internal `location /api/ { proxy_pass http://api:8000; }`. Listens on `:80` (HTTPS is terminated upstream by nginx-proxy).

- [ ] **Step 1: Write `web/nginx.conf`** — a `server` on `:80` with `root /usr/share/nginx/html;`. `location /api/ { proxy_pass http://api:8000; proxy_set_header Host $host; proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for; proxy_set_header X-Forwarded-Proto $scheme; }`. `location / { try_files $uri $uri/ /index.html; }` (SPA deep-link fallback). Long-cache hashed assets, no-cache `index.html`/`sw.js`.
- [ ] **Step 2: Write `web/Dockerfile`** — stage 1 `FROM node:20-alpine`, `WORKDIR /app`, `COPY web/package*.json`, `RUN npm ci`, `COPY web/ .`, `RUN npm run build`; stage 2 `FROM nginx:alpine`, `COPY web/nginx.conf /etc/nginx/conf.d/default.conf`, `COPY --from=build /app/dist /usr/share/nginx/html`. Add `web/.dockerignore` (`node_modules/`, `dist/`).
- [ ] **Step 3: Build and verify fallback.** `docker build -f web/Dockerfile -t ielts-web:test .` → succeeds; `docker run --rm -p 8080:80 ielts-web:test` then `curl -s -o /dev/null -w "%{http_code}" http://localhost:8080/` → `200` and `curl ... http://localhost:8080/review` → `200` (SPA fallback, not 404). (The `/api` proxy is exercised end-to-end in Task 5.)
- [ ] **Step 4:** stop the test container.
- [ ] **Step 5: Commit** `git add web/Dockerfile web/nginx.conf web/.dockerignore` → `feat(ops): web nginx image (serves SPA, proxies /api, deep-link fallback)`.

---

## Task 5: Compose — docker-compose.prod.yml + prod env + deploy doc

**Files:**
- Create: `docker-compose.prod.yml`
- Modify: `.env.example`
- Create: `docs/DEPLOY.md`

**Interfaces:**
- Consumes: the `api` (Task 3) and `web` (Task 4) images, `postgres:16`, the `backup` image (Task 6), the host's external network `main`.
- Produces: a four-service stack. `web`: builds Task 4, joins `main`, env `VIRTUAL_HOST`/`LETSENCRYPT_HOST`, `depends_on: api`. `api`: builds Task 3, env `DATABASE_URL`/`SYNC_DATABASE_URL`/`SECRET_KEY`/`SESSION_HTTPS_ONLY=true`/`TRUSTED_PROXY_HOSTS`/`SEED_ON_START`/`SEED_DIR=/data`, mounts `./pdf_vocabulary:/data:ro`, `depends_on: db` (healthy), `healthcheck` on `/api/health`. `db`: `postgres:16`, `POSTGRES_*` from env, volume `db-data`, `healthcheck pg_isready`. `backup`: Task 6, mounts `backups` volume, env `PGHOST=db` etc. Internal services are **not** published to the host; only `web` is reachable, via `main`.

- [ ] **Step 1: Write `docker-compose.prod.yml`** per the Interfaces block — compose spec, `networks: { main: { external: true }, internal: {} }`; put `api`/`db`/`backup` on `internal` and `web` on both; volumes `db-data`, `backups`; `restart: unless-stopped`; `api` single worker (image default).
- [ ] **Step 2: Update `.env.example`** with every prod var: `POSTGRES_USER/PASSWORD/DB`, `DATABASE_URL` + `SYNC_DATABASE_URL` pointing at host `db`, `SECRET_KEY=` (note: generate with `openssl rand -hex 32`), `SESSION_HTTPS_ONLY=true`, `TRUSTED_PROXY_HOSTS=*`, `VIRTUAL_HOST`, `LETSENCRYPT_HOST`, `SEED_ON_START=1`, `BACKUP_KEEP=14`, `BACKUP_CRON`. No real secrets.
- [ ] **Step 3: Validate.** `docker compose -f docker-compose.prod.yml --env-file .env.example config` → prints a resolved, error-free config (all variables interpolate, `main` marked external).
- [ ] **Step 4: Write `docs/DEPLOY.md`** — the one-page runbook: create the `main` network + nginx-proxy/acme-companion if absent; `cp .env.example .env` and fill secrets; `docker compose -f docker-compose.prod.yml up -d --build`; first boot seeds (`SEED_ON_START=1`) then flip it to `0`; how to restore from a backup dump; note the single-worker rate-limiter constraint.
- [ ] **Step 5: Commit** `git add docker-compose.prod.yml .env.example docs/DEPLOY.md` → `feat(ops): production docker-compose (web/api/db/backup) + deploy runbook`.

---

## Task 6: Backup — nightly pg_dump with retention

**Files:**
- Create: `ops/backup/Dockerfile`, `ops/backup/backup.sh`, `ops/backup/prune.py`
- Test: `ops/backup/test_prune.py`

**Interfaces:**
- Consumes: `postgres:16` client tools (`pg_dump`), `PGHOST=db`/`PGUSER`/`PGPASSWORD`/`PGDATABASE`, `BACKUP_KEEP` (int), `BACKUP_DIR=/backups`.
- Produces: `prune_old_backups(dir: str, keep: int) -> list[str]` — returns the filenames it deleted, keeping the `keep` newest `*.sql.gz` by name (names sort by timestamp) and removing the rest. `backup.sh` writes `ielts-YYYYmmdd-HHMMSS.sql.gz`, exits non-zero if `pg_dump` fails, then calls `prune.py`.

- [ ] **Step 1: Write the failing test** `ops/backup/test_prune.py`:
```python
# test_keeps_newest_n: create 5 files ielts-2026010{1..5}-000000.sql.gz in tmp_path;
#   prune_old_backups(tmp_path, keep=3) returns the 2 oldest names and leaves 3 newest on disk.
# test_keep_ge_count_deletes_nothing: 2 files, keep=5 -> returns [], both remain.
```
- [ ] **Step 2: Run, verify fail.** `cd ops/backup && python -m pytest test_prune.py -q` → FAIL (module/function missing).
- [ ] **Step 3: Implement** `prune.py` (`prune_old_backups` as specified; a `__main__` that reads `BACKUP_DIR`/`BACKUP_KEEP`). Write `backup.sh` (`set -euo pipefail`; `pg_dump | gzip > "$BACKUP_DIR/ielts-$(date +%Y%m%d-%H%M%S).sql.gz"`; `python prune.py`) and `ops/backup/Dockerfile` (`FROM postgres:16` + add python3 + the scripts; run via the container's cron or a `while sleep` loop driven by `BACKUP_CRON`).
- [ ] **Step 4: Run, verify pass.** `cd ops/backup && python -m pytest test_prune.py -q` → PASS.
- [ ] **Step 5: Commit** `git add ops/backup/` → `feat(ops): nightly pg_dump backup with retention prune`.

---

## Notes for the executor

- **Deferred to a later plan (NOT deploy blockers; spec permits):** the per-user FSRS optimiser weekly cron (spec §11 explicitly allows shipping py-fsrs defaults for all users first — if enabled later it needs its own image so a heavy ML dep never enters the `api` image, and no schema change); query perf hardening (catalog/queue `GROUP BY` + `DISTINCT-ON` rewrites toward the p95 targets); PWA offline polish; `npm audit`. None blocks a working v1 deploy.
- **Single worker is intentional:** the rate-limiter counters are in-process (spec §10). If the app later needs multiple workers, that is the point to move the limiter to a DB-backed counter — out of scope here.
- **Secrets:** only `.env.example` is committed; a real `.env` with `SECRET_KEY`, DB password, and hostnames lives on the VPS only.
- **Build context is the repo root** (so `api/` and `web/` and `pdf_vocabulary/` are reachable); each Dockerfile is selected with `-f` and copies its own subtree.

# Deploy runbook (single VPS, docker compose)

Stack: `web` (nginx + SPA, proxies `/api`) -> `api` (FastAPI) -> `db` (Postgres 16), plus `backup`
(nightly `pg_dump`). HTTPS is terminated by the host's nginx-proxy + acme-companion. Only `web` is
reachable (via the external `main` network); `api`, `db`, `backup` live on an internal network and
publish no ports.

## 1. One-time host setup

Create the shared network and the reverse proxy if they do not exist yet:

```sh
docker network inspect main >/dev/null 2>&1 || docker network create main

# nginx-proxy + acme-companion (skip if already running on this host)
docker run -d --name nginx-proxy --network main --restart unless-stopped \
  -p 80:80 -p 443:443 \
  -v certs:/etc/nginx/certs -v vhost:/etc/nginx/vhost.d -v html:/usr/share/nginx/html \
  -v /var/run/docker.sock:/tmp/docker.sock:ro \
  nginxproxy/nginx-proxy

docker run -d --name acme-companion --network main --restart unless-stopped \
  --volumes-from nginx-proxy \
  -v acme:/etc/acme.sh \
  -v /var/run/docker.sock:/var/run/docker.sock:ro \
  nginxproxy/acme-companion
```

DNS for your domain must point at the VPS before the first boot so Let's Encrypt can issue a cert.

## 2. Configure

```sh
cp .env.example .env
```

Edit `.env`:

- `SECRET_KEY` - generate with `openssl rand -hex 32` (compose refuses to start if empty).
- `POSTGRES_PASSWORD`, and the same user/password/db inside `DATABASE_URL` and `SYNC_DATABASE_URL`
  (host stays `db`; URL-encode special characters).
- `VIRTUAL_HOST` and `LETSENCRYPT_HOST` - your public hostname.
- Leave `SEED_ON_START=1` for the first boot.

`.env` holds secrets; never commit it.

## 3. First boot (migrate + seed)

**Populate seed data first.** The seeder reads `pdf_vocabulary/` on the host (bind-mounted read-only at
`/data`), and it must contain `all_vocabulary_merged.json`, `1000_common_phrases.json` and
`oxford_dictionary.json` before first boot. A fresh `git clone` may leave it empty (it is tracked as a
gitlink); if files are missing the api exits with a message naming them.

```sh
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml logs -f api   # wait for "Uvicorn running"
```

On start the api runs `alembic upgrade head`, then (because `SEED_ON_START=1`) seeds from
`pdf_vocabulary/` (mounted read-only at `/data`). Seeding is an idempotent upsert by natural key, so
it never destroys review history, but there is no reason to repeat it each restart. After the first
successful boot, set `SEED_ON_START=0` in `.env` and apply:

```sh
docker compose -f docker-compose.prod.yml up -d
```

To load updated source data later, set `SEED_ON_START=1`, `up -d`, then flip it back to `0`.

Check health: `docker compose -f docker-compose.prod.yml ps` (api should be `healthy`), then open
`https://<VIRTUAL_HOST>`.

## 4. Backups and restore

The `backup` service writes compressed `pg_dump` files to the `backups` volume on `BACKUP_CRON`
(evaluated on the container clock, which is UTC, not local time) and keeps the newest `BACKUP_KEEP`. List them:

```sh
docker compose -f docker-compose.prod.yml exec backup ls -lh /backups
```

Backups are plain SQL, gzip-compressed (`ielts-YYYYmmdd-HHMMSS.sql.gz`, i.e. `pg_dump | gzip`).

Restore (replaces current data). Stop the api so nothing writes during the restore:

```sh
docker compose -f docker-compose.prod.yml stop api web
# copy the chosen dump out of the backup container
docker compose -f docker-compose.prod.yml cp backup:/backups/<ielts-file>.sql.gz ./restore.sql.gz
docker compose -f docker-compose.prod.yml exec -T db sh -c   'dropdb -U "$POSTGRES_USER" --if-exists "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
gunzip -c restore.sql.gz | docker compose -f docker-compose.prod.yml exec -T db sh -c   'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
docker compose -f docker-compose.prod.yml up -d
```

Alembic's version table is part of the dump, so the api's migrate-on-start is a no-op afterwards.

## 5. Constraints and caveats

- **Single uvicorn worker.** The api runs with `--workers 1`. The auth rate-limiter is in-process
  memory; with more workers each would keep its own counters and the effective limit would multiply.
  Scale up only after moving the limiter to shared storage.
- **X-Forwarded-For is trusted end-to-end.** The lightweight anti-spam limiter keys on the client IP
  taken from `X-Forwarded-For` (via the app's `ProxyHeadersMiddleware`, driven by `TRUSTED_PROXY_HOSTS=*`; uvicorn is not started with `--proxy-headers`). `*` is acceptable
  only because api is unpublished and reachable solely through `web`. This is best-effort for v1: a
  determined client could spoof XFF through the proxy chain. Acceptable per spec section 10.
- Do not add `ports:` to `api`/`db`/`backup`; doing so breaks the trust assumption above.
- **CORS.** The SPA calls the API same-origin through the `web` proxy, so CORS is off by default
  (`CORS_ALLOWED_ORIGINS` empty). If the site can also be reached from a different origin than the
  API (e.g. the http variant of the hostname), browsers preflight cross-origin JSON calls and a
  missing CORS setup makes the preflight fail (`OPTIONS ... 405`), so register/login break while
  the API itself is healthy. Fix: set both scheme variants in `.env` and redeploy the api:
  `CORS_ALLOWED_ORIGINS=https://<host>,http://<host>`.
- Updating the app: `git pull && docker compose -f docker-compose.prod.yml up -d --build`
  (migrations run automatically).

#!/usr/bin/env bash
set -euo pipefail

# Migrate (no-op at head), optionally seed (idempotent UPSERT), then serve.
# Proxy trust is handled by the app-level ProxyHeadersMiddleware (TRUSTED_PROXY_HOSTS).
alembic upgrade head

if [ "${SEED_ON_START:-0}" = "1" ]; then
  python -m app.cli import-all "${SEED_DIR:-/data}"
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1

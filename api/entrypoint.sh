#!/usr/bin/env bash
set -euo pipefail

# Migrate (no-op at head), optionally seed (idempotent UPSERT), then serve.
# Proxy trust is handled by the app-level ProxyHeadersMiddleware (TRUSTED_PROXY_HOSTS).
alembic upgrade head

# Fail loudly (not with a Python traceback) when the bind-mounted seed dir is empty/incomplete.
check_seed_files() {
  local dir="$1" missing="" f
  for f in all_vocabulary_merged.json 1000_common_phrases.json oxford_dictionary.json; do
    [ -f "$dir/$f" ] || missing="$missing $f"
  done
  if [ -n "$missing" ]; then
    {
      echo "ERROR: seed data missing under $dir:$missing"
      echo "SEED_ON_START=1 needs the seed JSON files in pdf_vocabulary/ on the HOST (mounted at /data)."
      echo "A fresh git clone may leave pdf_vocabulary/ empty. Populate it before first boot,"
      echo "or set SEED_ON_START=0 to skip seeding. See docs/DEPLOY.md (section 3: Populate seed data)."
    } >&2
    return 1
  fi
}

if [ "${SEED_ON_START:-0}" = "1" ]; then
  check_seed_files "${SEED_DIR:-/data}" || exit 1
  python -m app.cli import-all "${SEED_DIR:-/data}"
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1

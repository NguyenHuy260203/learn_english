#!/bin/bash
# One backup run: plain-SQL pg_dump | gzip, then retention prune.
# pg_dump reads PGHOST/PGUSER/PGPASSWORD/PGDATABASE from the environment.
# pipefail makes a pg_dump failure fail the pipeline (gzip cannot mask it).
set -euo pipefail

out="$BACKUP_DIR/ielts-$(date +%Y%m%d-%H%M%S).sql.gz"
tmp="$out.partial"   # not *.sql.gz, so prune never counts a half-written dump

if ! pg_dump --no-owner | gzip > "$tmp"; then
  rm -f "$tmp"
  echo "backup: pg_dump failed" >&2
  exit 1
fi
mv "$tmp" "$out"
echo "backup: wrote $out"

python3 "$(dirname "$0")/prune.py"

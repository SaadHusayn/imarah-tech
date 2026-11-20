#!/usr/bin/env bash
# Restore a dump made by backup.sh into an EMPTY database (local fallback / disaster recovery).
#
#   infra/scripts/restore.sh backups/imarah-20261123-180000.dump
#   DATABASE_URL=postgresql://.../imarah infra/scripts/restore.sh <file>
#
# Refuses to run if the target already has an alembic_version table, so a live database is
# never overwritten by accident.
set -euo pipefail
FILE="${1:?usage: restore.sh <dump file>}"
URL="${DATABASE_URL:-postgresql://imarah:imarah@localhost:5432/imarah}"
URL="${URL/postgresql+psycopg:/postgresql:}"
run() {
  if command -v "$1" >/dev/null 2>&1; then "$@"; else
    docker run --rm -i --network host -v "$(cd "$(dirname "$FILE")" && pwd):/in" postgres:16-alpine "$@"
  fi
}
if run psql "$URL" -tAc "select to_regclass('public.alembic_version') is not null" | grep -q t; then
  echo "target database is not empty (alembic_version exists) — refusing to restore" >&2
  exit 1
fi
SRC="$FILE"; command -v pg_restore >/dev/null 2>&1 || SRC="/in/$(basename "$FILE")"
run pg_restore --no-owner --no-privileges --exit-on-error --dbname="$URL" "$SRC"
echo "restored $FILE"

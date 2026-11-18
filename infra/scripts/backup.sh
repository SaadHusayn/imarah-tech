#!/usr/bin/env bash
# Database backup (NFR-14). Custom-format dump that pg_restore can load selectively.
#
#   infra/scripts/backup.sh                      # local docker DB
#   DATABASE_URL=postgresql://... infra/scripts/backup.sh   # hosted (use the DIRECT url, not the pooler)
#
# Writes backups/imarah-<UTC timestamp>.dump (git-ignored). Uploaded files live in object
# storage and are NOT in this dump; see docs/deployment.md §7 for copying the bucket.
set -euo pipefail
URL="${DATABASE_URL:-postgresql://imarah:imarah@localhost:5432/imarah}"
URL="${URL/postgresql+psycopg:/postgresql:}"
OUT_DIR="$(cd "$(dirname "$0")/../.." && pwd)/backups"
mkdir -p "$OUT_DIR"
FILE="$OUT_DIR/imarah-$(date -u +%Y%m%d-%H%M%S).dump"

if command -v pg_dump >/dev/null 2>&1; then
  pg_dump --format=custom --no-owner --no-privileges --dbname="$URL" --file="$FILE"
else  # no local client: use the postgres image (same major version as the server)
  docker run --rm --network host -v "$OUT_DIR:/out" postgres:16-alpine \
    pg_dump --format=custom --no-owner --no-privileges --dbname="$URL" --file="/out/$(basename "$FILE")"
fi
echo "backup written: $FILE ($(du -h "$FILE" | cut -f1))"

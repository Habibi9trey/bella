#!/usr/bin/env bash
# Daily database backup, keeping the last 14 days.
# Usage: scripts/backup.sh [backup-folder]      (default: ./backups)
# Schedule it once a day, e.g. cron:  15 3 * * *  cd /srv/bella && scripts/backup.sh
# Needs DATABASE_URL (Postgres) or falls back to the local db.sqlite3.
set -euo pipefail

DIR="${1:-backups}"
KEEP_DAYS=14
STAMP="$(date -u +%Y-%m-%dT%H%M%SZ)"
mkdir -p "$DIR"

if [[ "${DATABASE_URL:-}" == postgres* ]]; then
  OUT="$DIR/bellas-$STAMP.dump"
  pg_dump --format=custom --no-owner --dbname="$DATABASE_URL" --file="$OUT"
else
  OUT="$DIR/bellas-$STAMP.sqlite3"
  sqlite3 db.sqlite3 ".backup '$OUT'"
fi
gzip -f "$OUT"
echo "Backup written: $OUT.gz"

# Keep 14 days of backups.
find "$DIR" -maxdepth 1 -name 'bellas-*.gz' -type f -mtime +$((KEEP_DAYS - 1)) -print -delete

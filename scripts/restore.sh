#!/usr/bin/env bash
# Restore a backup made by scripts/backup.sh. THIS REPLACES THE CURRENT DATA.
# Usage: scripts/restore.sh backups/bellas-2026-12-09T031500Z.dump.gz
set -euo pipefail

FILE="${1:?Give the backup file to restore}"
read -r -p "This replaces all current site data with $FILE. Type RESTORE to continue: " ok
[[ "$ok" == "RESTORE" ]] || { echo "Cancelled."; exit 1; }

if [[ "$FILE" == *.dump.gz ]]; then
  : "${DATABASE_URL:?Set DATABASE_URL to the Postgres database to restore into}"
  gunzip -c "$FILE" | pg_restore --clean --if-exists --no-owner --dbname="$DATABASE_URL"
elif [[ "$FILE" == *.sqlite3.gz ]]; then
  cp db.sqlite3 "db.sqlite3.before-restore" 2>/dev/null || true
  gunzip -c "$FILE" > db.sqlite3
else
  echo "Unknown backup type: $FILE"; exit 1
fi
echo "Restored from $FILE."

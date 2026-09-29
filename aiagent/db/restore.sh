#!/usr/bin/env bash
# Restore the aiagent PostgreSQL database from a backup taken by db/backup.sh.
#
#   ./db/restore.sh                          # newest dump in db/backups/
#   ./db/restore.sh myaibuddy_20260929.dump # a specific dump
#
# DESTRUCTIVE: drops and recreates every table in the target database.
set -euo pipefail

COMPOSE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BACKUP_DIR="$COMPOSE_DIR/aiagent/db/backups"
CONTAINER="${AIAGENT_DB_CONTAINER:-aiagent-db}"

USER="$(grep -E '^AIAGENT_POSTGRES_USER=' "$COMPOSE_DIR/.env" | cut -d= -f2-)"
DB="$(grep -E '^AIAGENT_POSTGRES_DB=' "$COMPOSE_DIR/.env" | cut -d= -f2-)"

if [ $# -ge 1 ]; then
    DUMP="$BACKUP_DIR/$1"
else
    DUMP="$(ls -t "$BACKUP_DIR"/*.dump 2>/dev/null | head -1 || true)"
fi

[ -n "${DUMP:-}" ] && [ -f "$DUMP" ] || { echo "No dump found in $BACKUP_DIR"; exit 1; }

echo "==> restoring $DUMP into $DB on $CONTAINER"
docker exec "$CONTAINER" pg_isready -U "$USER" -d "$DB" >/dev/null

docker cp "$DUMP" "$CONTAINER:/tmp/restore.dump"
docker exec "$CONTAINER" pg_restore -U "$USER" -d "$DB" \
    --clean --if-exists --no-owner /tmp/restore.dump
docker exec "$CONTAINER" rm -f /tmp/restore.dump

echo "==> tables now:"
docker exec "$CONTAINER" psql -U "$USER" -d "$DB" -c '\dt'

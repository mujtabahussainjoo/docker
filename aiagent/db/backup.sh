#!/usr/bin/env bash
# Logical backup of the aiagent PostgreSQL database.
#
#   ./db/backup.sh              -> myaibuddy_YYYYmmdd_HHMMSS.dump + .sql
#
# The pgdata bind mount is owned by the container user (uid 999), so the host
# cannot read it - always dump through the container.
set -euo pipefail

COMPOSE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CONTAINER="${AIAGENT_DB_CONTAINER:-aiagent-db}"

USER="$(grep -E '^AIAGENT_POSTGRES_USER=' "$COMPOSE_DIR/.env" | cut -d= -f2-)"
DB="$(grep -E '^AIAGENT_POSTGRES_DB=' "$COMPOSE_DIR/.env" | cut -d= -f2-)"
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="$COMPOSE_DIR/aiagent/db/backups/${DB}_${STAMP}"

mkdir -p "$COMPOSE_DIR/aiagent/db/backups"

echo "==> dumping $DB from $CONTAINER (user=$USER)"
docker exec "$CONTAINER" pg_dump -U "$USER" -d "$DB" -Fc -f "/tmp/${DB}.dump"
docker cp "$CONTAINER:/tmp/${DB}.dump" "${OUT}.dump"
docker exec "$CONTAINER" rm -f "/tmp/${DB}.dump"

docker exec "$CONTAINER" pg_dump -U "$USER" -d "$DB" > "${OUT}.sql"

ls -lh "${OUT}.dump" "${OUT}.sql"
echo "==> done"

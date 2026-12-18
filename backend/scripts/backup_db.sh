#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
mkdir -p "$BACKUP_DIR"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DB_NAME="${POSTGRES_DB:-wintershift}"
OUT_FILE="$BACKUP_DIR/wintershift-${TIMESTAMP}.sql"

pg_dump -h "${POSTGRES_HOST:-localhost}" -p "${POSTGRES_PORT:-5432}" -U "${POSTGRES_USER:-aryanprajapati}" "$DB_NAME" > "$OUT_FILE"
echo "Database backup written to $OUT_FILE"

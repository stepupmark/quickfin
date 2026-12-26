#!/usr/bin/env bash
#
# Dump the Accounting PostgreSQL database in pg_dump custom format and rotate
# old backups. Database credentials are read from .env and never printed.
set -euo pipefail

ENV_FILE="${ENV_FILE:-/home/ubuntu/accounting/.env}"
BACKUP_DIR="${BACKUP_DIR:-/home/ubuntu/accounting-backups}"
KEEP="${KEEP:-14}"

log() { printf '[backup] %s\n' "$*"; }
die() { printf '[backup] ERROR: %s\n' "$*" >&2; exit 1; }

[ -f "$ENV_FILE" ] || die "missing $ENV_FILE"

# Load DB settings from .env. Values stay in the environment of this process
# only; nothing is echoed to the terminal or the journal.
# shellcheck disable=SC1090
. "$ENV_FILE"

: "${POSTGRES_DB:?POSTGRES_DB is not set in $ENV_FILE}"
: "${POSTGRES_USER:?POSTGRES_USER is not set in $ENV_FILE}"
POSTGRES_HOST="${POSTGRES_HOST:-127.0.0.1}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"

# Directory is readable only by the owner.
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="$BACKUP_DIR/${POSTGRES_DB}_${timestamp}.dump"
partial="${target}.partial"

# PGPASSWORD is used only for this pg_dump invocation and is never printed.
export PGPASSWORD="${POSTGRES_PASSWORD:-}"

# Dump to a temporary .partial file and rename it to .dump only after success,
# so a failed or interrupted run never leaves a file that looks like a backup.
log "writing backup to $target"
umask 077  # files are created with mode 600
if ! pg_dump \
    --format=custom \
    --no-owner \
    --host="$POSTGRES_HOST" \
    --port="$POSTGRES_PORT" \
    --username="$POSTGRES_USER" \
    --dbname="$POSTGRES_DB" \
    --file="$partial"; then
    rm -f -- "$partial"
    die "pg_dump failed; removed partial file $partial"
fi

unset PGPASSWORD
mv -- "$partial" "$target"
chmod 600 "$target"
log "backup complete: $target"

# --- Rotation: only after the new backup succeeded ---------------------------
# Keep the newest $KEEP dumps (by modification time) and delete the rest.
mapfile -t old_backups < <(ls -1t "$BACKUP_DIR"/*.dump 2>/dev/null | tail -n +$((KEEP + 1)))
if [ "${#old_backups[@]}" -gt 0 ]; then
    for file in "${old_backups[@]}"; do
        log "removing old backup $file"
        rm -f -- "$file"
    done
fi
log "rotation complete (keeping newest $KEEP)"

#!/usr/bin/env bash
#
# Deploy the Accounting app from an already-updated working tree.
#
# Run as the non-root deploy user (e.g. ubuntu) AFTER "git pull --ff-only".
# This script never runs git, apt, or any database DDL: it only builds the
# frontend, backs up the database, updates the venv, migrates, collects static
# files and restarts the single "accounting" service.
set -euo pipefail

APP_DIR="/home/ubuntu/accounting"
VENV="$APP_DIR/venv"
ENV_FILE="$APP_DIR/.env"
FRONTEND_DIR="$APP_DIR/frontend"
FRONTEND_DEST="/var/www/accounting/frontend"
BACKUP_SCRIPT="$APP_DIR/deploy/backup.sh"
SERVICE_NAME="accounting"

log() { printf '[update] %s\n' "$*"; }
die() { printf '[update] ERROR: %s\n' "$*" >&2; exit 1; }

# --- Preflight: these checks run BEFORE anything is changed ------------------

# Never run as root.
if [ "$(id -u)" -eq 0 ]; then
    die "do not run this script as root; run it as the deploy user (e.g. ubuntu) instead"
fi

# Required files.
[ -f "$ENV_FILE" ] || die "missing $ENV_FILE; create it from .env.production.example"
[ -f "$BACKUP_SCRIPT" ] || die "missing $BACKUP_SCRIPT"
[ -d "$FRONTEND_DIR" ] || die "missing $FRONTEND_DIR"

# Node and npm must be present and Node must be v20 or newer.
# This script never installs Node.
if ! command -v node >/dev/null 2>&1; then
    die "node is not installed or not on PATH; install Node 20+ manually (this script will not install it)"
fi
if ! command -v npm >/dev/null 2>&1; then
    die "npm is not installed or not on PATH; install Node 20+ manually (this script will not install it)"
fi
NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
if [ "$NODE_MAJOR" -lt 20 ]; then
    die "Node $(node -v) is older than v20; upgrade Node manually (this script will not install it)"
fi

# Every manage.py command runs against production settings.
export DJANGO_SETTINGS_MODULE=config.settings.prod

# --- 1. Build the frontend ---------------------------------------------------
log "installing frontend dependencies (npm ci)"
( cd "$FRONTEND_DIR" && npm ci )

log "building frontend (npm run build)"
( cd "$FRONTEND_DIR" && npm run build )

# --- 2. Database backup ------------------------------------------------------
log "running database backup"
bash "$BACKUP_SCRIPT"

# --- 3. Backend dependencies -------------------------------------------------
log "installing backend requirements into the venv"
"$VENV/bin/pip" install --upgrade pip
"$VENV/bin/pip" install -r "$APP_DIR/requirements/prod.txt"

# --- 4. Deployment checks ----------------------------------------------------
log "running manage.py check --deploy"
( cd "$APP_DIR" && "$VENV/bin/python" manage.py check --deploy )

# --- 5. Migrations -----------------------------------------------------------
log "applying migrations"
( cd "$APP_DIR" && "$VENV/bin/python" manage.py migrate --noinput )

# --- 6. Static files ---------------------------------------------------------
log "collecting static files"
( cd "$APP_DIR" && "$VENV/bin/python" manage.py collectstatic --noinput )

# --- 7. Publish the frontend (only after a successful build) -----------------
[ -f "$FRONTEND_DIR/dist/index.html" ] || die "frontend build produced no dist/index.html; not publishing"
log "publishing frontend to $FRONTEND_DEST"
mkdir -p "$FRONTEND_DEST"
rsync -a --delete "$FRONTEND_DIR/dist/" "$FRONTEND_DEST/"

# --- 8. Restart only this service -------------------------------------------
log "restarting $SERVICE_NAME service"
sudo systemctl restart "$SERVICE_NAME"

log "update complete"

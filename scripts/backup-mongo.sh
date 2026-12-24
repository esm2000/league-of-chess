#!/usr/bin/env bash
# Dump the game database to a compressed archive and optionally copy it off the server.
#
# Run from cron on the server (see docs/deployment.md). Reads the MongoDB credentials
# from the running mongo container, so no password is stored in this script.
#
#   BACKUP_DIR      where archives are kept locally (default: ~/backups/league-of-chess)
#   BACKUP_KEEP_DAYS  local archives older than this are deleted (default: 7)
#   BACKUP_REMOTE   rclone destination such as "spaces:my-bucket/league-of-chess".
#                   Read from the environment or from .env. Unset = local only.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$HOME/backups/league-of-chess}"
BACKUP_KEEP_DAYS="${BACKUP_KEEP_DAYS:-7}"

cd "$PROJECT_DIR"

if [ -z "${BACKUP_REMOTE:-}" ] && [ -f .env ]; then
    BACKUP_REMOTE="$(grep -E '^BACKUP_REMOTE=' .env | tail -n 1 | cut -d= -f2- || true)"
fi

mkdir -p "$BACKUP_DIR"
archive="$BACKUP_DIR/game_db-$(date -u +%Y%m%dT%H%M%SZ).archive.gz"

# The credentials are expanded inside the container, from its own environment.
docker compose exec -T mongo sh -c \
    'mongodump --quiet --username "$MONGO_INITDB_ROOT_USERNAME" --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --db game_db --archive --gzip' \
    > "$archive.partial"
mv "$archive.partial" "$archive"
echo "$(date -u +%FT%TZ) wrote $archive ($(du -h "$archive" | cut -f1))"

if [ -n "${BACKUP_REMOTE:-}" ]; then
    rclone copy "$archive" "$BACKUP_REMOTE"
    echo "$(date -u +%FT%TZ) copied to $BACKUP_REMOTE"
else
    echo "$(date -u +%FT%TZ) BACKUP_REMOTE is not set: the backup exists on this server only"
fi

find "$BACKUP_DIR" -name 'game_db-*.archive.gz' -mtime "+$BACKUP_KEEP_DAYS" -delete

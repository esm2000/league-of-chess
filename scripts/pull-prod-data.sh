#!/usr/bin/env bash
# Copy the production database into the local MongoDB as "prod_copy", for looking into
# bug reports without touching the live data. Run this on your own machine.
#
#   ./scripts/pull-prod-data.sh
#
# Needs PROD_SSH (for example "user@203.0.113.10") in the environment or in .env, an SSH
# key that can log in to the server, and a local MongoDB on localhost:27017
# (docker compose -f docker-compose.dev.yml up -d mongo).
#
# The dump runs inside the server's mongo container, which reads the database password
# from its own environment, so the password never leaves the server. Nothing on the
# server is changed. The local copy is replaced on every run; local "game_db" is untouched.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [ -z "${PROD_SSH:-}" ] && [ -f .env ]; then
    PROD_SSH="$(grep -E '^PROD_SSH=' .env | tail -n 1 | cut -d= -f2- || true)"
fi
if [ -z "${PROD_SSH:-}" ]; then
    echo "Set PROD_SSH (for example user@server-ip) in the environment or in .env" >&2
    exit 2
fi

PROD_PATH="${PROD_PATH:-league-of-chess}"
LOCAL_DB="${LOCAL_DB:-prod_copy}"
LOCAL_MONGO_URI="${LOCAL_MONGO_URI:-mongodb://host.docker.internal:27017}"

archive="$(mktemp)"
trap 'rm -f "$archive"' EXIT

echo "Dumping game_db on $PROD_SSH ..."
ssh -o BatchMode=yes "$PROD_SSH" "cd '$PROD_PATH' && docker compose exec -T mongo sh -c 'mongodump --quiet --username \"\$MONGO_INITDB_ROOT_USERNAME\" --password \"\$MONGO_INITDB_ROOT_PASSWORD\" --authenticationDatabase admin --db game_db --archive --gzip'" > "$archive"

if ! gzip -t "$archive" 2>/dev/null; then
    echo "The dump is empty or damaged; the local copy was left as it was" >&2
    exit 1
fi

echo "Restoring into local database \"$LOCAL_DB\" ..."
docker run --rm -i mongo:7 mongorestore --quiet --uri "$LOCAL_MONGO_URI" \
    --drop --archive --gzip --nsFrom 'game_db.*' --nsTo "$LOCAL_DB.*" < "$archive"

docker run --rm mongo:7 mongosh --quiet "$LOCAL_MONGO_URI/$LOCAL_DB" --eval '
    db.getCollectionNames().sort().forEach(name => print("  " + name + ": " + db[name].countDocuments({})))'
echo "Done. The copy is in the local database \"$LOCAL_DB\"."

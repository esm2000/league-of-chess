#!/usr/bin/env bash
# Deploy the stack on the server: get the images, run the backend tests, and only if
# they pass start or replace the running services.
#
#   ./scripts/deploy.sh          build the images on this machine (default)
#   ./scripts/deploy.sh pull     pull prebuilt images from the registry instead
#
# If the tests fail, nothing that is currently running is touched.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
mode="${1:-build}"

remove_test_database() {
    docker compose --profile test rm --stop --force mongo-test >/dev/null 2>&1 || true
}
trap remove_test_database EXIT

case "$mode" in
    build) docker compose --profile test build ;;
    pull) docker compose pull backend caddy ;;
    *) echo "usage: $0 [build|pull]" >&2; exit 2 ;;
esac

echo
echo "=== Running backend tests (the running site is not affected) ==="
if ! docker compose --profile test run --rm test; then
    echo
    echo "=== Tests FAILED: nothing was deployed, the running version is unchanged ===" >&2
    exit 1
fi

echo
echo "=== Tests passed: starting services ==="
docker compose up -d --no-build --remove-orphans
docker compose ps

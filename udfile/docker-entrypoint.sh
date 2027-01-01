#!/bin/sh
set -e

PUID="${PUID:-1000}"
PGID="${PGID:-1000}"

addgroup -g "$PGID" udfile 2>/dev/null || true
adduser -D -u "$PUID" -G udfile udfile 2>/dev/null || true

mkdir -p "$FILES_DIR"
chown -R udfile:udfile "$FILES_DIR"

exec su-exec "udfile:$PGID" python /app/server.py --host 0.0.0.0 --port 8000

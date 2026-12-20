#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
dir="data/backups/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$dir"
docker compose exec -T db pg_dump -Fc -U ei events > "$dir/db.dump"
docker compose exec -T app python -m tarfile -c /tmp/media.tar.gz data/media
docker compose cp app:/tmp/media.tar.gz "$dir/media.tar.gz"
test -s "$dir/db.dump"
tar -tzf "$dir/media.tar.gz" >/dev/null
touch "$dir/complete"

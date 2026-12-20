#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if ! docker compose version >/dev/null 2>&1; then
    if command -v docker >/dev/null; then
        echo "Cần Docker Compose v2."
        exit 1
    fi
    apt-get update
    apt-get install -y docker.io docker-compose-v2
    systemctl enable --now docker
fi
docker info >/dev/null
if [[ ! -e .env ]]; then
    if [[ -n $(ss -Hlt 'sport = :80 or sport = :443') ]]; then
        echo 'Cổng 80 hoặc 443 đang được dùng. Kiểm tra proxy trước khi triển khai.'
        exit 1
    fi
    if [[ -n $(docker volume ls -q --filter "label=com.docker.compose.project=$(basename "$PWD")" --filter label=com.docker.compose.volume=pg) ]]; then
        echo 'Đã có dữ liệu PostgreSQL. Khôi phục .env trước khi tiếp tục.'
        exit 1
    fi
    (
        umask 077
        set -C
        printf 'SECRET_KEY=%s\nPOSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 48)" "$(openssl rand -hex 32)" > .env
    )
fi
docker compose config -q
docker compose up -d --build
for attempt in {1..60}; do
    if curl -fsS --max-time 5 --resolve mt.eigroup.io:443:127.0.0.1 https://mt.eigroup.io/admin/login/ 2>/dev/null | grep 'id_username' >/dev/null; then
        echo "HTTPS OK — https://mt.eigroup.io/admin/"
        exit 0
    fi
    sleep 5
done
echo 'Kiểm tra DNS và docker compose logs --tail 50 app proxy'
exit 1

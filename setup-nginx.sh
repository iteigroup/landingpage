#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
site=/etc/nginx/conf.d/mt.eigroup.io.conf
[[ -s .env && -d /etc/nginx/conf.d ]] || { echo 'Cần .env và Nginx trên máy chủ'; exit 1; }
config=$(nginx -T)
if [[ -e $site ]]; then
    grep -Fq 'proxy_pass http://127.0.0.1:18081;' "$site" || { echo "Kiểm tra $site đã tồn tại"; exit 1; }
elif grep -Eq 'server_name[^;]*mt\.eigroup\.io' <<< "$config"; then
    echo 'Đã có cấu hình mt.eigroup.io. Dừng để tránh ghi đè.'
    exit 1
fi
if [[ ! -e compose.override.yaml ]]; then
    [[ -z $(ss -Hlt 'sport = :18081') ]] || { echo 'Cổng 18081 đang bận'; exit 1; }
    cp -n nginx.override.yaml compose.override.yaml
fi
cmp nginx.override.yaml compose.override.yaml
services=$(docker compose config --services)
if grep -qx proxy <<< "$services"; then echo 'Caddy vẫn bật'; exit 1; fi
docker compose up -d db app worker
ready() {
    curl -fsS --max-time 4 -H 'Host: mt.eigroup.io' -H 'X-Forwarded-Proto: https' http://127.0.0.1:18081/admin/login/ 2>/dev/null | grep id_username >/dev/null
}
for i in {1..60}; do ready && break; sleep 2; done
ready || { docker compose logs --tail 20 app; exit 1; }
if [[ ! -e $site ]]; then
    cp -n mt.nginx "$site"
    if ! nginx -t; then mv "$site" "$site.disabled-$$"; exit 1; fi
fi
config=$(nginx -T)
grep -Fq "# configuration file $site:" <<< "$config" || { echo 'Nginx chưa nạp conf.d'; exit 1; }
systemctl reload nginx
if ! grep -q 'ssl_certificate ' "$site"; then
    if ! command -v certbot >/dev/null; then
        apt-get update
        apt-get install -y certbot python3-certbot-nginx
    fi
    certbot --nginx --redirect -d mt.eigroup.io
fi
curl -fsS --resolve mt.eigroup.io:443:127.0.0.1 https://mt.eigroup.io/admin/login/ | grep id_username >/dev/null
echo 'HTTPS OK — https://mt.eigroup.io/admin/'

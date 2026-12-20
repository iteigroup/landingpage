#!/bin/sh
set -eu
cd "$(dirname "$0")"
export UV_CACHE_DIR="${UV_CACHE_DIR:-/tmp/ei-uv-cache}"
[ -x .venv/bin/python ] || uv venv --python 3.12
uv pip sync --python .venv/bin/python requirements.txt
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py staffgroup
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py check

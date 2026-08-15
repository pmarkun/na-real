#!/bin/sh
set -eu

runtime_data_dir="${DATA_DIR:-/data}"
seed_archive="$runtime_data_dir/seed-data.tar.gz"
seed_marker="$runtime_data_dir/.seed-loaded"

mkdir -p "$runtime_data_dir"
if [ -f "$seed_archive" ] && { [ ! -f "$seed_marker" ] || [ "$seed_archive" -nt "$seed_marker" ]; }; then
    tar -xzf "$seed_archive" -C "$runtime_data_dir"
    touch "$seed_marker"
fi

alembic -c apps/api/alembic.ini upgrade head
exec uvicorn app.main:app \
    --app-dir apps/api \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --proxy-headers \
    --forwarded-allow-ips="*"

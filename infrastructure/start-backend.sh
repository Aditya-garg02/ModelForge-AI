#!/bin/sh
set -eu
python -m alembic upgrade head
exec python -m uvicorn backend.app.main:app --host 0.0.0.0 --port "${PORT:-8000}" \
    --no-proxy-headers --limit-concurrency "${MF_MAX_ACTIVE_REQUESTS:-32}"

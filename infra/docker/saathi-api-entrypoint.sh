#!/bin/sh
# Start the Saathi 2.0 API. MIGRATE_ON_START=true applies Alembic migrations first (fine for a single replica;
# with several, run `alembic upgrade head` once as a release step instead).
set -eu

if [ "${MIGRATE_ON_START:-false}" = "true" ]; then
    alembic upgrade head
fi

# Proxy headers are trusted only from FORWARDED_ALLOW_IPS (the load balancer), so rate limits see real clients.
exec uvicorn saathi_api.main:app \
    --app-dir services \
    --host 0.0.0.0 \
    --port "${PORT:-8200}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --proxy-headers \
    --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-127.0.0.1}" \
    --no-server-header \
    --no-access-log

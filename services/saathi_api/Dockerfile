# Saathi 2.0 API (FastAPI), production image. Build from the repo root:
#   docker build -f services/saathi_api/Dockerfile -t saathi-api-py .
#   make docker-api
# Runs as a non-root user on a read-only-friendly layout; secrets and keys come only from the environment
# (SAATHI_ENCRYPTION_KEYS, SAATHI_BLIND_INDEX_KEY, SAATHI_JWT_SECRET, DATABASE_URL, ...). Deploy in an Indian
# region (spec §11 data residency) behind a TLS-terminating proxy. Scale with replicas rather than
# WEB_CONCURRENCY: rate limits and the signals scheduler are per process.

# --- build: compile wheels for every dependency -------------------------------------------------------------
FROM python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY pyproject.toml ./
RUN python -m venv /venv \
    && /venv/bin/pip install --upgrade pip \
    && /venv/bin/pip install .

# --- runtime ---------------------------------------------------------------------------------------------------
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/services \
    PATH=/venv/bin:$PATH \
    SAATHI_ENV=production \
    LOG_FORMAT=json \
    SAATHI_OBJECT_STORE_DIR=/data/objects \
    PORT=8200 \
    WEB_CONCURRENCY=1 \
    MIGRATE_ON_START=false
# Used only while DATABASE_URL is unset or blank, so a bare `docker run` starts on a SQLite file the non-root user can
# write. A DATABASE_URL set by the platform (Render, compose) wins.
ENV SAATHI_DEFAULT_DATABASE_URL=sqlite:////data/db/saathi2.sqlite3

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin saathi \
    && mkdir -p /data/objects /data/db && chown -R saathi:saathi /data

COPY --from=build /venv /venv
WORKDIR /app
COPY alembic.ini ./
COPY core ./core
COPY db ./db
COPY integrations ./integrations
COPY mcp_servers ./mcp_servers
COPY services/saathi_api ./services/saathi_api
COPY config ./config
COPY playbooks ./playbooks
COPY data/fixtures ./data/fixtures
COPY data/samples ./data/samples
COPY infra/docker/saathi-api-entrypoint.sh /usr/local/bin/saathi-api-entrypoint
RUN chmod 0755 /usr/local/bin/saathi-api-entrypoint && python -m compileall -q /app

USER saathi
EXPOSE 8200
VOLUME ["/data/objects"]
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=2)"
ENTRYPOINT ["saathi-api-entrypoint"]

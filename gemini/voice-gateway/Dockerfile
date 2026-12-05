# FinSaathi voice gateway (Cloud Run: WebSocket, session affinity). Build from the repo root:
#   docker build -f gemini/voice-gateway/Dockerfile -t finsaathi-voice-gateway .
# Runs the ADK live runner in-process, so the image carries gemini/agents too. It checks the 2.0 API's access tokens,
# redacts logs, and reads consented data through the API's tool gateway with its core package, so it needs the API's
# SAATHI_JWT_SECRET, DATABASE_URL and encryption keys. Credentials come from the runtime service account on Cloud Run,
# or mounted Application Default Credentials locally; never from the image.

FROM python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY pyproject.toml ./
RUN python -m venv /venv \
    && /venv/bin/pip install --upgrade pip \
    && /venv/bin/pip install ".[gemini]"

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/gemini/voice-gateway \
    PATH=/venv/bin:$PATH \
    SAATHI_ENV=production \
    PORT=8080
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin finsaathi
COPY --from=build /venv /venv
WORKDIR /app
COPY core ./core
COPY db ./db
COPY integrations ./integrations
COPY mcp_servers ./mcp_servers
COPY config ./config
COPY playbooks ./playbooks
COPY data/fixtures ./data/fixtures
COPY data/samples ./data/samples
COPY gemini ./gemini
RUN python -m compileall -q /app
USER finsaathi
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=2)"
CMD ["sh", "-c", "exec uvicorn voice_gateway.main:app --host 0.0.0.0 --port \"$PORT\""]

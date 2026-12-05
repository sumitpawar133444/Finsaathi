# FinSaathi ADK agents, served by ADK's FastAPI server for local development and testing. Build from the repo root:
#   docker build -f gemini/agents/Dockerfile -t finsaathi-agents .
# The hosted text channel runs the same agent code on Vertex AI Agent Engine (G6), not this image. Tools read
# consented data through the 2.0 API's tool gateway, so it needs the API's DATABASE_URL and encryption keys.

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
    PYTHONPATH=/app \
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
HEALTHCHECK --interval=30s --timeout=3s --start-period=30s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=2)"
CMD ["sh", "-c", "exec uvicorn gemini.agents.main:app --host 0.0.0.0 --port \"$PORT\""]

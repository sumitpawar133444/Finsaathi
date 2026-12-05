# Standards-compliant claim exchange (sandbox access pending): a local stand-in for NHCX. Build from the repo root:
#   docker build -f gemini/claims_exchange/Dockerfile -t finsaathi-claims-exchange .
# Local and demo use only (synthetic payer, generated keys). The 2.0 API refuses NHCX_TARGET=local in production.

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
    SAATHI_ENV=dev \
    NHCX_LOCAL_KEYS_DIR=/keys \
    PORT=8080
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin finsaathi \
    && mkdir -p /keys && chown finsaathi /keys
COPY --from=build /venv /venv
WORKDIR /app
COPY core ./core
COPY db ./db
COPY integrations ./integrations
COPY mcp_servers ./mcp_servers
COPY config ./config
COPY data/fixtures ./data/fixtures
COPY gemini ./gemini
RUN python -m compileall -q /app
USER finsaathi
VOLUME ["/keys"]
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=2)"
CMD ["sh", "-c", "exec uvicorn gemini.claims_exchange.main:app --host 0.0.0.0 --port \"$PORT\""]

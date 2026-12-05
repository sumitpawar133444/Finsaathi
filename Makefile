COMPOSE := docker compose -f infra/docker-compose.yml -f infra/docker-compose.gemini.yml --env-file .env

ifeq ($(OS),Windows_NT)
  PY := .venv/Scripts/python.exe
  export PYTHONPATH := .;services;gemini/voice-gateway
else
  PY := .venv/bin/python
  export PYTHONPATH := .:services:gemini/voice-gateway
endif
SAATHI_API_URL ?= http://localhost:8200
# The 2.0 API as the Android emulator sees the host machine.
MOBILE_API_URL ?= http://10.0.2.2:8200
# The voice gateway (live voice) as the Android emulator sees the host machine.
MOBILE_VOICE_URL ?= http://10.0.2.2:8400
FLUTTER ?= flutter

.DEFAULT_GOAL := help
.PHONY: help install install-py dev dev-local api migrate mcp down logs test test-v1 test-py lint-py typecheck build \
	seed seed-local mobile-get mobile-run test-mobile mobile-fixtures mobile-apk mobile-aab demo docker-api website test-website \
	docker-website dev-gemini check-gemini docker-gemini aa-sandbox-check nhcx-sandbox-check dev-claims-exchange \
	nhcx-profiles voice-bench voice-bench-plan agent-engine-deploy gemini-enterprise-register

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-12s %s\n", $$1, $$2}'

.env:
	cp .env.example .env
	@echo "Created .env from .env.example. Add local keys there; never commit it."

install: install-py ## Install Node (v1) and Python (2.0) dependencies
	npm ci

install-py: ## Create .venv and install the Python backend with dev tools
	python3 -m venv .venv || python -m venv .venv
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install ".[dev,gemini]"

dev: .env ## Start the full stack in Docker: v1 (:8000), mock MCP (:8100), 2.0 API (:8200), website (:8300), Gemini services (voice :8400, agents :8401, claims exchange :8404), Postgres
	$(COMPOSE) up --build

dev-gemini: .env ## Run only the Gemini services locally without Docker (:8400, :8401, :8404)
	$(PY) -m gemini.dev

check-gemini: ## Start the Gemini services without Docker, check every /health, then stop
	$(PY) -m gemini.dev --check

aa-sandbox-check: ## Setu AA sandbox end to end by polling (PHONE=10-digit mobile; without PHONE, credentials only)
	$(PY) scripts/setu_sandbox_check.py $(if $(PHONE),--phone $(PHONE),--token-only)

nhcx-sandbox-check: ## NHCX sandbox access: session token, certificates, our key (TOKEN=1 for the token only)
	$(PY) scripts/nhcx_sandbox_check.py $(if $(TOKEN),--token-only,)

dev-local: .env ## Run the v1 API and web app locally with hot reload (no Docker)
	npm run dev

api: .env migrate ## Run the 2.0 API locally with reload on :8200 (DATABASE_URL from .env, else SQLite); migrates first
	$(PY) -m uvicorn saathi_api.main:app --app-dir services --reload --port 8200

migrate: ## Apply Alembic migrations to DATABASE_URL (default: data/saathi2.sqlite3)
	$(PY) -m alembic upgrade head

mcp: .env ## Run only the mock partner MCP servers locally on :8100
	PORT=8100 npm run mcp

down: ## Stop the Docker stack (add V=1 to also delete its volumes)
	$(COMPOSE) down $(if $(V),-v,)

logs: ## Follow logs from the Docker stack
	$(COMPOSE) logs -f

test: test-v1 test-py ## Everything: v1 typecheck + tests, then 2.0 lint, types and tests

test-v1: ## v1: typecheck both projects and run the Node test suite
	npm run typecheck
	npm test

test-py: lint-py ## 2.0: ruff, mypy --strict and pytest
	$(PY) -m pytest

lint-py: ## 2.0: ruff and mypy
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .
	$(PY) -m mypy core db integrations mcp_servers services/saathi_api gemini tests scripts/demo_run.py scripts/setu_sandbox_check.py scripts/nhcx_sandbox_check.py scripts/build_nrces_profiles.py

demo: ## Play the §13 Rahul demo offline in-process and check every figure (docs/DEMO_SCRIPT.md)
	$(PY) scripts/demo_run.py

website: ## Run the 2.0 website on http://localhost:5180 against the local 2.0 API (make api)
	npm run website:dev

test-website: ## 2.0 website: typecheck and tests
	npm run website:test

docker-api: ## Build the 2.0 API production image
	docker build -f services/saathi_api/Dockerfile -t saathi-api-py .

docker-website: ## Build the 2.0 website production image (nginx; /api proxied to the API)
	docker build -f apps/website/Dockerfile -t saathi-website .

docker-gemini: ## Build the Gemini service images
	docker build -f gemini/voice-gateway/Dockerfile -t finsaathi-voice-gateway .
	docker build -f gemini/agents/Dockerfile -t finsaathi-agents .
	docker build -f gemini/claims_exchange/Dockerfile -t finsaathi-claims-exchange .

dev-claims-exchange: .env ## Only the local claim exchange (NHCX stand-in, sandbox access pending) on :8404
	$(PY) -m uvicorn gemini.claims_exchange.main:app --port 8404

voice-bench-plan: ## Voice bench: which scripted lines are recorded, and what a run would do
	$(PY) gemini/voice-gateway/tests/voice_bench plan

voice-bench: ## Voice bench against a running gateway (USER_ID=<uuid>; ARGS for filters, e.g. ARGS="--language hi --publish")
	$(PY) gemini/voice-gateway/tests/voice_bench run --user $(USER_ID) $(ARGS)

agent-engine-deploy: ## Deploy or update FinSaathi (staff) on Vertex AI Agent Engine (API_URL=<public https saathi-api>)
	$(PY) gemini/agent_engine/deploy.py --api-url $(API_URL) $(ARGS)

gemini-enterprise-register: ## Create the OAuth authorization and register the agent in a Gemini Enterprise app (APP=<app id>)
	$(PY) gemini/agent_engine/register.py authorization
	$(PY) gemini/agent_engine/register.py agent --app-id $(APP)

nhcx-profiles: ## Rebuild config/fhir/nrces_profiles.json from the NRCeS package (ndhm.in) in the FHIR registry
	$(PY) scripts/build_nrces_profiles.py

typecheck: ## Typecheck the v1 API and web app
	npm run typecheck

build: ## Build the web app
	npm run build

seed: .env ## Docker stack: reset v1 saved state, then POST /dev/seed/rahul on the 2.0 API
	$(COMPOSE) stop api
	$(COMPOSE) run --rm --no-deps api sh -c 'rm -f /app/var/saathi.sqlite3 /app/var/saathi.sqlite3-shm /app/var/saathi.sqlite3-wal'
	$(COMPOSE) up -d api
	curl -fsS -X POST "$(SAATHI_API_URL)/dev/seed/rahul"
	@echo

seed-local: ## Local: reset v1 saved state, migrate, and seed the Rahul scenario into DATABASE_URL
	npm run reset
	$(PY) -m alembic upgrade head
	$(PY) -m saathi_api.seed

mobile-get: ## Flutter app: fetch packages and generate the en/hi/mr strings
	cd apps/mobile && $(FLUTTER) pub get && $(FLUTTER) gen-l10n

mobile-run: ## Flutter app: run on a device or emulator against the local 2.0 API
	cd apps/mobile && $(FLUTTER) run --dart-define=SAATHI_API_URL=$(MOBILE_API_URL) --dart-define=SAATHI_VOICE_URL=$(MOBILE_VOICE_URL)

test-mobile: ## Flutter app: format check, flutter analyze and widget/unit tests
	cd apps/mobile && dart format --output=none --set-exit-if-changed lib test && $(FLUTTER) analyze && $(FLUTTER) test

mobile-fixtures: ## Re-capture the API responses the Flutter tests read (after changing a response shape)
	$(PY) apps/mobile/tool/export_fixtures.py

mobile-apk: ## Flutter app: obfuscated release APK (set SAATHI_API_URL, SAATHI_VOICE_URL and their CERT_PINS for production)
	cd apps/mobile && $(FLUTTER) build apk --release --obfuscate --split-debug-info=build/symbols \
		--dart-define=SAATHI_API_URL=$(SAATHI_API_URL) --dart-define=SAATHI_CERT_PINS=$(SAATHI_CERT_PINS) \
		--dart-define=SAATHI_VOICE_URL=$(SAATHI_VOICE_URL) --dart-define=SAATHI_VOICE_CERT_PINS=$(SAATHI_VOICE_CERT_PINS)

mobile-aab: ## Flutter app: signed App Bundle for Google Play (needs android/key.properties, an https SAATHI_API_URL and SAATHI_CERT_PINS)
	@case "$(SAATHI_API_URL)" in https://*) ;; *) echo "SAATHI_API_URL must be the public https API"; exit 1;; esac
	@test -n "$(SAATHI_CERT_PINS)" || (echo "SAATHI_CERT_PINS is required for a store build"; exit 1)
	cd apps/mobile && $(FLUTTER) build appbundle --release --obfuscate --split-debug-info=build/symbols \
		--dart-define=SAATHI_API_URL=$(SAATHI_API_URL) --dart-define=SAATHI_CERT_PINS=$(SAATHI_CERT_PINS) \
		--dart-define=SAATHI_VOICE_URL=$(SAATHI_VOICE_URL) --dart-define=SAATHI_VOICE_CERT_PINS=$(SAATHI_VOICE_CERT_PINS) \
		--dart-define=SAATHI_HELPLINE=$(SAATHI_HELPLINE)

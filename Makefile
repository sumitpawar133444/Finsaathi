COMPOSE := docker compose -f infra/docker-compose.yml --env-file .env

ifeq ($(OS),Windows_NT)
  PY := .venv/Scripts/python.exe
  export PYTHONPATH := .;services
else
  PY := .venv/bin/python
  export PYTHONPATH := .:services
endif
SAATHI_API_URL ?= http://localhost:8200
# The 2.0 API as the Android emulator sees the host machine.
MOBILE_API_URL ?= http://10.0.2.2:8200
FLUTTER ?= flutter

.DEFAULT_GOAL := help
.PHONY: help install install-py dev dev-local api migrate mcp down logs test test-v1 test-py lint-py typecheck build \
	seed seed-local mobile-get mobile-run test-mobile mobile-fixtures mobile-apk mobile-aab demo docker-api website test-website \
	docker-website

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
	$(PY) -m pip install ".[dev]"

dev: .env ## Start the full stack in Docker: v1 (:8000), mock MCP (:8100), 2.0 API (:8200), Postgres, Redis
	$(COMPOSE) up --build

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
	$(PY) -m mypy core db integrations mcp_servers services/saathi_api tests scripts/demo_run.py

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
	cd apps/mobile && $(FLUTTER) run --dart-define=SAATHI_API_URL=$(MOBILE_API_URL)

test-mobile: ## Flutter app: format check, flutter analyze and widget/unit tests
	cd apps/mobile && dart format --output=none --set-exit-if-changed lib test && $(FLUTTER) analyze && $(FLUTTER) test

mobile-fixtures: ## Re-capture the API responses the Flutter tests read (after changing a response shape)
	$(PY) apps/mobile/tool/export_fixtures.py

mobile-apk: ## Flutter app: obfuscated release APK (set SAATHI_API_URL and SAATHI_CERT_PINS for production)
	cd apps/mobile && $(FLUTTER) build apk --release --obfuscate --split-debug-info=build/symbols \
		--dart-define=SAATHI_API_URL=$(SAATHI_API_URL) --dart-define=SAATHI_CERT_PINS=$(SAATHI_CERT_PINS)

mobile-aab: ## Flutter app: signed App Bundle for Google Play (needs android/key.properties, an https SAATHI_API_URL and SAATHI_CERT_PINS)
	@case "$(SAATHI_API_URL)" in https://*) ;; *) echo "SAATHI_API_URL must be the public https API"; exit 1;; esac
	@test -n "$(SAATHI_CERT_PINS)" || (echo "SAATHI_CERT_PINS is required for a store build"; exit 1)
	cd apps/mobile && $(FLUTTER) build appbundle --release --obfuscate --split-debug-info=build/symbols \
		--dart-define=SAATHI_API_URL=$(SAATHI_API_URL) --dart-define=SAATHI_CERT_PINS=$(SAATHI_CERT_PINS) \
		--dart-define=SAATHI_HELPLINE=$(SAATHI_HELPLINE)

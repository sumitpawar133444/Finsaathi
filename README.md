# FinSaathi (Paytm Saathi 2.0)

A voice-first money companion for Indian families in a crisis: a hospital bill at 2 AM, a deposit the family can't
cover, a payment that went wrong. You talk to FinSaathi in English, Hindi, Marathi or Hinglish. It gathers the facts
from consented bank data, the insurance policy and the insurer's answer. A deterministic decision engine then works
out what the family can pay now and how to cover the rest. Nothing is filed, sent or paid until the family approves
with their voice and their fingerprint or face, on their own phone.

Built for the Google Gemini hackathon:
- **Voice:** Gemini Live API (`gemini-3.8-live`).
- **Reasoning and tools:** Gemini 3.8 Flash on Vertex AI, with Google ADK agents.
- **Hospital and insurer staff:** the same case through a FinSaathi agent on Vertex AI Agent Engine, for Gemini
  Enterprise.

Every person, account, policy and hospital in this repository is synthetic.

## Try the demo

1. Run the stack locally (see [Setup](#setup)) with `DEMO_MODE=true`.
2. Open the website and press **Try the demo**.
3. You get your own synthetic family, signed in as Rahul. Baba (his father, the policy holder) is in hospital.

What to try:
- Raise a Money SOS for Baba by voice or text.
- Look at the plan, where every figure shows its source.
- Approve it: a wrong amount spoken is refused. The correct phrase plus a device signature carries it out.
- Switch to Baba with **Act as Baba** to see what the owner sees.

How the demo is set up:
- Each visitor's family is separate.
- It is deleted after 24 hours.
- It is linked to Account Aggregator sandbox test accounts (see below).
- A public deployment link will be added at submission (G8).

## What is live, what is sandbox, what is simulated

| Part | Status today | Notes |
|---|---|---|
| Voice conversation | **Live**: Gemini Live API on Vertex AI (`gemini-3.8-live`, us-central1) | Measured; see [Voice bench](#voice-bench) |
| Reasoning, tool calls, staff agent | **Live**: Gemini 3.8 Flash on Vertex AI (global endpoint) | |
| Staff channel | **Deployed** on Vertex AI Agent Engine (`reasoningEngines/2331412426995531776`, us-central1) | Gemini Enterprise registration waits for a Gemini Enterprise app and an OAuth client (`make gemini-enterprise-register`) |
| Account Aggregator | **Sandbox**: Setu's FIU sandbox (adapter checked against Setu's docs) | Waiting for Setu Bridge credentials. Until then, `INTEGRATIONS_MODE=offline` and the demo use synthetic bank data, labelled so |
| Health claims (NHCX) | **Standards-compliant local exchange**: NHCX paths, JWE, signed callbacks, FHIR bundles checked against the NRCeS profiles (`ndhm.in` 6.5.0) | **ABDM sandbox access granted** (13 Dec 2026): the session token and the payer's certificate from the NHCX registry are checked live from India (`scripts/nhcx_sandbox_check.py`). The gateway answers 403 to GitHub-hosted runners, so the CI job runs on demand only. Pre-auths switch to the NHCX sandbox (`NHCX_TARGET=sandbox`) once FinSaathi is registered as an NHCX provider participant |
| Approvals | **Real cryptography**: Android Keystore and iOS Secure Enclave P-256 keys behind strong biometrics, and WebAuthn passkeys on the web | Device-side checks on physical phones still to do |
| Insurer, hospital/TPA, lender, UPI payment links, bank blocking, grievance desk, credit bureau | **Simulated** partners with synthetic data (`mcp_servers/`, `integrations/bureau/mock.py`) | Same tool contracts a real partner would get |

**Production needs regulated partners**:
- **Bank data:** an AA data user (an FIU) for real bank data.
- **Claims:** NHCX participant onboarding for hospitals and insurers.
- **Payments:** a payment gateway.
- **Lending:** an RBI-regulated lender.
- **Credit reports:** a credit bureau.

None of that is claimed here.

## Architecture

```mermaid
flowchart LR
  subgraph Clients
    A[Flutter app<br/>Android / iOS]
    W[React website]
    GE[Gemini Enterprise<br/>hospital desk, insurer helpline]
  end
  A -- audio over WebSocket --> VG
  W -- audio over WebSocket --> VG
  A -- HTTPS --> API
  W -- HTTPS --> API
  GE --> AE

  VG[voice-gateway<br/>FastAPI, ADK live runner<br/>VAD, barge-in, limits] -- Live API --> GL[(Gemini Live<br/>gemini-3.8-live)]
  VG -- specialists as tools --> GF[(Gemini 3.8 Flash)]
  AE[ADK staff agent<br/>Vertex AI Agent Engine] -- staff OAuth token --> API
  AE --> GF

  API[saathi-api<br/>FastAPI] --> CORE[core: decision engine,<br/>tool gateway, approvals,<br/>consent, audit ledger]
  VG --> CORE
  CORE --> DB[(PostgreSQL<br/>encrypted columns,<br/>hash-chained audit)]
  CORE --> AA[Setu AA sandbox]
  CORE --> NHCX[NHCX exchange<br/>local, NRCeS profiles]
  CORE --> MCP[simulated partners<br/>insurer, hospital, lender,<br/>payments, bank]
```

- **voice-gateway** (`gemini/voice-gateway`): streams 16 kHz PCM from the apps to the Gemini Live API through ADK's
  live runner, and streams the reply back. It handles barge-in, transcripts and per-turn latency.
  - Spoken approval confirmations go to code, not the model.
  - Session limits and the cost meter are in `voice_gateway/limits.py`.
- **saathi-api** (`services/saathi_api`, `core/`, `db/`): cases, plans, consent, Family Circle, approvals, NHCX, the
  staff endpoints and the demo. Every tool call goes through one gateway that checks the following and audits the
  result:
  - the playbook allowlist;
  - AA consent for the purpose;
  - Family Circle scopes;
  - for writes, a single-use approval token.
- **Staff agent** (`gemini/agent_engine`): one ADK agent with two tools (look up a case, prepare a pre-auth draft)
  and no write tool. It calls saathi-api with the staff member's own Google token from Gemini Enterprise.
- **Clients**: `apps/mobile` (Flutter, published as FinSaathi) and `apps/website` (React + TypeScript + Tailwind).

**Rules the code enforces** (from [AGENTS.md](AGENTS.md)):
- **No LLM money maths:** every amount comes from `core/decision` or `core/signals`, and agents may read numbers out
  but never produce them. The staff agent replaces any reply that states an amount no tool returned.
- **Evidence:** every figure carries `source`, `source_ref` and `observed_at`.
- **Commission never ranks:** no commission, payout or margin field reaches option scoring.
- **Consent first:** no AA fetch without an active consent for that purpose. Revoking a consent deletes its data.
- **Approvals:** every write needs a single-use, 120-second approval token bound to the exact intent, obtained by a
  spoken confirmation checked by code and a device signature (plan §5). A family member can never move a parent's
  money.

The full product spec is [docs/SAATHI_2.0_SPEC.md](docs/SAATHI_2.0_SPEC.md) and the Gemini build plan is
[docs/GEMINI_PROTOTYPE_PLAN.md](docs/GEMINI_PROTOTYPE_PLAN.md).

## Hardening

**Rate limits** (`config/rules/rate_limits.yaml`):

| What | Limit |
|---|---|
| Sign-in codes | 3 per phone and 20 per address in 10 minutes. Wrong codes lock a number after 5 |
| API calls | 600 a minute per user |
| Speech provider calls | Per user |
| Demo starts | 5 an hour per address |
| Staff calls | 120 a minute per staff member |
| Voice connections | 30 a minute per address |
| Voice sessions | 12 an hour per user, counted in the database so the limit holds across gateway instances |
| Typed messages in voice | 30 a minute per session |

**Voice cost caps** (`config/rules/voice_session.yaml`):
- **Pricing:** priced at Google's published Gemini 3.8 Live rates. The Live API bills each turn for the whole
  context window, so the gateway adds up every turn's reported usage. Turns without a report are estimated from the
  audio it measured.
- **Per session:** $0.40, 15 minutes, 10 minutes of listening, or 60 turns, whichever comes first. At 80% the user
  and the agent are told to wrap up. At the cap, the reply in progress finishes and the socket closes with code 4408.
- **Admission:** at most 2 open sessions per user, and a daily voice budget across all users ($15). Every session's
  cost is recorded in `voice_sessions`.
- **Measured:** a one-turn session cost $0.004 (2 Dec 2026, live `gemini-3.8-live`).

**Structured logs with trace IDs**:
- Every log line is JSON with `severity`, the request or voice-session ID and a trace ID. Personal data is redacted
  first.
- With `GOOGLE_CLOUD_PROJECT` set, lines also carry `logging.googleapis.com/trace`, so Cloud Logging groups each
  request's lines.
- The trace comes from the caller's `traceparent` or Cloud Run's `X-Cloud-Trace-Context`. It is returned as
  `traceparent`, sent to voice clients in the `ready` message, stored with each voice session, and forwarded by the
  staff agent.
- OpenTelemetry export to Cloud Trace turns on with `OTEL_EXPORTER_OTLP_ENDPOINT`.

## Voice bench

`gemini/voice-gateway/tests/voice_bench` plays recorded utterances through the gateway's real WebSocket, mixed with
background noise at several levels, and records:
- end of speech to the first audio byte;
- whether the amount, relation, hospital and intent were heard;
- whether the read-back was correct.

It writes Markdown and CSV reports grouped by language and noise level, plus a stressed-speaker set (fast,
emotional, self-correcting, barge-in).

**Latest run: synthetic smoke test, 2 Dec 2026.** Two Gemini TTS voices, 48 utterances in four languages, 240 runs
against live `gemini-3.8-live` from a laptop in India. The utterances and noise are synthetic, so this tests the
pipeline; it is not the benchmark. Full report:
[docs/voice_bench/smoke-2026-12-02](docs/voice_bench/smoke-2026-12-02/VOICE_BENCH.md).

| Noise (speech-to-noise) | Runs | Cut in early | p50 ms | p95 ms | Amount heard | Read-back correct |
|---|---:|---|---:|---:|---|---|
| clean | 16 | 0% | 1,600 | 1,751 | 100% | 81% |
| traffic, 10 dB | 16 | 0% | 1,413 | 1,530 | 100% | 88% |
| traffic, 0 dB | 16 | 0% | 1,406 | 1,530 | 100% | 88% |
| crowded room, 10 dB | 16 | 0% | 1,410 | 1,521 | 100% | 81% |
| crowded room, 0 dB | 16 | 29% | 1,388 | 2,619 | 62% | 44% |

Key findings:
- **Barge-in:** stopped the reply in 100% of runs, about 430–530 ms after the speaker started, except in 0 dB crowd
  babble (25%).
- **Crowd babble at 0 dB** is the weak spot. The gateway cut in before the speaker finished in 67–86% of fast,
  emotional and self-correcting lines.

The published benchmark (`docs/VOICE_BENCH.md`) needs recordings from volunteers. `voice_bench run --publish`
refuses synthetic speakers or noise. To run it: `make voice-bench-plan`, then `make voice-bench USER_ID=<user id>`.

## Setup

**Prerequisites:**
- Python 3.11 or newer.
- Node.js 22 or newer for the website.
- Flutter stable for the app.
- Google Cloud CLI with Application Default Credentials (`gcloud auth application-default login`) on a project with
  Vertex AI enabled.

```powershell
make install-py                    # .venv with the 2.0 backend and dev tools
Copy-Item .env.example .env        # then fill in GOOGLE_CLOUD_PROJECT and friends
make migrate                       # SQLite at data/saathi2.sqlite3 unless DATABASE_URL is set
make api                           # saathi-api on http://localhost:8200
make dev-gemini                    # voice gateway (:8400) and the other Gemini services
make website                       # website on http://localhost:5180
```

Useful settings in `.env`:
- `INTEGRATIONS_MODE=sandbox|offline`: `sandbox` (default) talks to Setu's AA sandbox and needs `SETU_*`. `offline`
  uses the synthetic AA and payer for development.
- `NHCX_TARGET=local|sandbox`: the local standards-compliant exchange (`make dev-claims-exchange`) or the ABDM
  sandbox once credentials arrive.
- `DEMO_MODE=true`: turns on **Try the demo**.
- `GOOGLE_API_KEY` or ADC, `GEMINI_LIVE_MODEL`, `GEMINI_MODEL`: see `.env.example`.
- `RATE_LIMITS_ENABLED=false`: for load tools such as the voice bench on your own machine. Cost caps always apply.

Other entry points:
- **App:** `make mobile-get && make mobile-run`.
- **Docker:** `make dev` runs the whole stack (needs Docker Compose 2.24 or newer).
- **Staff agent:** `make agent-engine-deploy API_URL=<public saathi-api URL>`, then
  `make gemini-enterprise-register APP=<app id>`. Details are in [CHANGELOG.md](CHANGELOG.md) under G6.

**Tests:**
- `make test-py`: ruff, mypy `--strict` and pytest.
- `make test-website`: the website.
- `make test-mobile`: `flutter analyze` and the app's tests.
- `make demo`: plays the Rahul story offline and checks every figure.

## Deploy

Pushes to `main` deploy the demo:
- **API on Render** ([`render.yaml`](render.yaml)): `services/saathi_api` as a Docker web service with a free
  PostgreSQL database, in dev mode with the mock AA. Migrations run on start. Secrets and URLs
  (`SAATHI_API_PUBLIC_URL`, `SAATHI_WEB_ORIGINS`, encryption keys) are set in the Render dashboard.
- **Website on Vercel** ([`apps/website/vercel.json`](apps/website/vercel.json)): project root `apps/website`.
  `/api/*` is rewritten to the Render API, so the sign-in cookie stays first-party. If the Render host changes,
  update it in the rewrite and in the CSP `connect-src`. Build-time variables: `VITE_SITE_URL`,
  `VITE_SAATHI_API_ORIGIN` (the Render URL, for the live case timeline), `VITE_SAATHI_DEMO_TOOLS=true`, and
  `VITE_SAATHI_VOICE_ORIGIN` once a voice gateway is hosted. Add the gateway's `wss://` origin to `connect-src`.

The voice gateway, agents and claims exchange are not part of this deployment; they run locally (`make dev`) or on
Google Cloud.

## Repository layout

| Path | What |
|---|---|
| `services/saathi_api`, `core/`, `db/` | The 2.0 API, domain logic (decision engine, gateway, approvals, consent) and data model with Alembic migrations |
| `gemini/` | Voice gateway, ADK agents, the staff agent for Agent Engine, the local claims exchange |
| `integrations/` | AA (Setu sandbox), NHCX, bureau and speech adapters behind interfaces |
| `mcp_servers/` | Simulated partners (insurer, hospital/TPA, lender, payments, bank controls, grievance) |
| `config/rules/` | Rules with their source and last-verified date: regulatory timelines, caps, limits, prices |
| `apps/mobile`, `apps/website` | The FinSaathi app and website |
| `data/fixtures/` | Synthetic people and records |
| `services/api`, `apps/web` | The v1 Node prototype, kept working |

The v1 app's guide and the 2.0 API's feature-by-feature reference are in [docs/REFERENCE.md](docs/REFERENCE.md).
Milestone notes, measurements and open `TODO(verify)` items are in [CHANGELOG.md](CHANGELOG.md).

## Data and secrets

- **No real data:** synthetic people and test accounts only. Fixture and demo phone numbers use the invalid +91 0
  prefix, so no number can reach a real subscriber, and production refuses OTP sign-in to them.
- **Secrets:** they stay in `.env` locally and in Secret Manager when deployed, never in the repository.
- **Not a certification:** security and consent here are prototype design, not a compliance certification.

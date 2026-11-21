# Saathi v1 audit (M0)

Audit of the v1 codebase against `docs/SAATHI_2.0_SPEC.md` and `AGENTS.md`, written before any 2.0 feature work.
Status key: **Exists** (meets the spec as written), **Partial** (something equivalent exists but differs or falls short),
**Missing** (nothing equivalent). Paths refer to the post-M0 layout; section 9 maps old paths to new ones.

Baseline at audit time: 109/109 backend tests pass, both projects typecheck, the web app builds. The same holds after
the M0 restructure.

## 1. Headline findings

1. **The v1 backend is TypeScript, not Python.** v1 is Node.js 22+ / Express 5 / TypeScript, with LangGraph.js, the
   official MCP TypeScript SDK, zod schemas, `node:sqlite` storage and `node:test` + supertest. `AGENTS.md` conventions
   (Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic, pytest, ruff, mypy) describe a stack that does not exist
   in this repo yet. **This is the main open decision before M1** (section 10).
2. **The demo persona is Neha, not Rahul.** v1 fixtures cover Neha (hospital gap: cover ₹55,000, pay now ₹10,000,
   gap ₹15,000), Arjun, Riya and a support desk user. There is no Rahul or Baba data and no fixture clock beyond a
   fixed `DEMO_DATE`.
3. **The live timeline is Server-Sent Events, not WebSocket.** The spec says "keep v1 WebSocket timeline"; v1 actually
   streams `GET /api/cases/:id/events` as SSE (it works on Vercel). No automated test covers the stream itself.
4. **Storage is a JSON blob per case in SQLite.** Cases, audit events, preferences, goals and partner events are five
   SQLite tables. None of the §4 relational model, Postgres, pgvector, Alembic or app-level encryption exists.
5. **The trust core is solid and worth keeping.** Deterministic money maths with tests, a playbook-scoped MCP gateway
   (allowlist, schema, case scope, consent, payload-hash-bound approvals, audit), an LLM numeric guard, and partner
   servers that are real MCP servers reachable in-process or over Streamable HTTP.
6. **Regulatory values and weights are in code, not config.** Score weights, the confidence threshold, RBI TAT and
   ₹100/day compensation, and affordability caps live in TypeScript, playbook YAML or fixtures; `config/rules/` does not
   exist yet (AGENTS rule 8).

## 2. What v1 contains

| Area | Location | Notes |
|---|---|---|
| API (Express) | `services/api/src/app.ts`, `routes/*` | All routes under `/api`; partner MCP servers under `/mcp/<server>` |
| Conversation engine | `services/api/src/assistant/*` | Rule-based NLU (English, Hinglish, Devanagari), slot filling, quick replies |
| Agent graph | `services/api/src/agent/graph.ts`, `nodes.ts` | LangGraph.js: classifier → consent gate → context retriever → policy RAG → bill/transaction/EMI auditor → decision → explainer, plus human review, action preparer, action tracker |
| Decision engine | `decision.ts`, `hospitalDecision.ts`, `coverage.ts`, `afford.ts`, `credit.ts`, `forecast.ts`, `playbooks/declarative.ts` | Deterministic; option scoring on cost/risk/time/effort |
| MCP gateway | `services/api/src/mcp/gateway.ts`, `tools.ts`, `clients.ts`, `servers.ts` | 35 tools across identity + 8 partner servers |
| Playbooks | `playbooks/*.yaml`, `services/api/src/playbooks/*` | 6 playbooks; safe expression language (no eval) for declarative ones |
| Actions and partners | `actions.ts`, `partners.ts` | Prepare → approve (JWT bound to payload hash) → gated writes; n8n webhook or local simulated partner |
| Integrations | `integrations.ts`, `assistant/language.ts` | OpenAI (analysis, interpretation, Q&A, OCR, translation) and Sarvam (STT, translate, TTS), both optional |
| Storage | `db.ts` | SQLite via `node:sqlite`; `:memory:` in tests, `/tmp` on Vercel |
| Web app | `apps/web/src` | React 19 + Vite + TypeScript, plain CSS (not Tailwind); Money SOS, chat, plan drawer, "Why this plan?", evidence, audit view, passport, specialist desk, insights, goals, consent settings |
| Fixtures | `data/fixtures/*.json` | Synthetic users, profiles, statements, transactions, loans, offers, policy documents, holdings, credit reports |
| Deploy | `Dockerfile`, `vercel.json`, `scripts/vercel-build.mjs`, `.github/workflows/ci.yml` | Single container; Vercel Build Output API; CI runs typecheck, test, build |

## 3. Repository structure (§2)

| Spec path | Status | v1 / M0 state |
|---|---|---|
| `AGENTS.md`, `docs/SAATHI_2.0_SPEC.md`, `docs/V1_AUDIT.md` | Exists | Spec renamed from `SAATHI_2.0_BUILD_SPEC.md` to the name `AGENTS.md` expects |
| `docs/DEMO_SCRIPT.md` | Missing | M8 |
| `apps/web` | Exists | Moved from `frontend/` in M0. Uses plain CSS, not Tailwind |
| `apps/mobile`, `apps/console` | Missing | Placeholders. v1 has an in-web specialist desk (`SpecialistDesk.tsx`) that seeds the console |
| `services/api` | Partial | Moved from `server/` in M0. Express/TS, not FastAPI. Still contains everything that §2 splits into `core/`, `integrations/` and `mcp_servers/` (see section 9) |
| `core/*`, `integrations/*` | Missing | Placeholders; v1 equivalents live in `services/api/src` |
| `mcp_servers/*` | Partial | Placeholders. v1 mock servers are `services/api/src/mcp/servers.ts` + `tools.ts`; M0 added `services/api/src/mcpServers.ts` to host them standalone |
| `playbooks/` | Exists | Moved from `data/playbooks/` in M0 |
| `config/rules`, `config/benchmarks` | Missing | Placeholders |
| `data/fixtures` | Partial | Moved from `data/*.json` in M0; Neha/Arjun/Riya, no Rahul |
| `data/samples` | Missing | Sample policy/bill content is inline JSON in `sample_documents.json`, no files |
| `db/migrations` | Missing | Placeholder; v1 creates SQLite tables at startup |
| `tests/{unit,integration,golden,e2e}` | Partial | Placeholders. v1's 15 test files stay in `services/api/test` |
| `infra/docker-compose.yml` | Exists | Added in M0 |
| `infra/github/workflows/ci.yml` | Partial | CI stays at `.github/workflows/ci.yml`, the only place GitHub Actions reads workflows from |

## 4. Architecture (§3)

| Component | Status | v1 evidence and gap |
|---|---|---|
| API edge: JWT auth | Partial | HS256 JWTs with role scopes (`auth.ts`); login is user ID + demo passcode, not phone OTP; no refresh |
| API edge: rate limiting | Partial | Login only (`rateLimit.ts`, in-memory) |
| API edge: request IDs | Missing | |
| Signals engine | Partial | `alerts.ts` (EMI shortfall, failed refund, unusual debit), `forecast.ts` (day-by-day balance), `twin.ts`; all over fixtures, on demand, no scheduler, no AA data |
| AI orchestrator | Exists | LangGraph.js graph with 12 bounded nodes; Appeal drafter, Dispute agent and Fraud responder are missing |
| Decision engine | Partial | Gap, affordability, EMI, APR, option scoring exist with tests; readiness score missing; weights hard-coded |
| Family permissions | Missing | |
| Playbook registry | Exists | YAML + zod schema; gateway denies tools a playbook does not declare |
| MCP gateway | Partial | Allowlist per playbook, schema validation, case scope, consent, payload-bound approval, duplicate-write guard, audit. Missing: family-scope check, consent-template check, `acting_for_user_id`. Output sanitising is limited to contact redaction before LLM calls |
| AA provider | Partial | Mock MCP tools `aa.request_consent` / `aa.fetch_fi_data` / `aa.fetch_holdings` return fixture data; no `AAProvider` interface, no sandbox adapter |
| Paytm Payments MCP | Partial | Mock `payments.*` tools; names differ from the official server (section 7) |
| Postgres + pgvector, Redis, object storage, audit ledger | Missing | SQLite only; Postgres and Redis now run in the Compose stack but are not used yet |

## 5. Data model (§4)

v1 stores each case as one JSON document. Equivalent shapes exist inside the case payload for several tables.

| Table | Status | v1 equivalent |
|---|---|---|
| `users` | Partial | `data/fixtures/users.json` (ID, name, role, demo passcode); no phone, language, dob or city |
| `family_circles`, `family_members`, `family_scopes` | Missing | |
| `aa_consents` | Missing | Case-local `ConsentRecord` (`purpose`, `status`, timestamps) and standing consents (`records`/`ai`/`voice`) in `user_preferences` |
| `fi_snapshots`, `accounts`, `transactions` | Missing | Fixture JSON (`payments.json`, `statements.json`, `customer_profiles.json`) |
| `policies`, `policy_clauses` | Partial | Policies with clauses in `sample_documents.json`; keyword retrieval (`documents.ts`), no embeddings |
| `cases` | Partial | `cases` table (`case_id`, `customer_id`, JSON payload); no `acting_for_user_id` |
| `case_facts` | Partial | `Fact` has `source {type, ref}` and `confidence`; no `observed_at` |
| `case_options` | Partial | `ResolutionOption` in the case payload with score components and guardrails; no commission fields |
| `approvals` | Partial | Approval JWT claims plus `approved_at`/`approved_by` on `CaseAction`; no `method` or stored signature |
| `actions` | Partial | `CaseAction` with `payload_hash`, `idempotency_key`, `partner_requests` |
| `timeline_events` | Partial | Timeline array in the case payload |
| `alerts` | Partial | Computed on read; only dismissals are stored |
| `readiness_scores`, `money_owed`, `appeals`, `vault_documents` | Missing | |
| `audit_log` | Partial | `audit_events` (actor, event, tool, scope, decision, detail); **not hash-chained**, no `on_behalf_of_user_id` or `consent_id` |

## 6. Features (§1, §5, §6)

| Spec | Priority | Status | v1 evidence and gap |
|---|---|---|---|
| §5 AA consent flow + revoke with deletion | P0 | Missing | Simulated consent handle only; no templates, webhooks, provider adapter, encrypted snapshots or deletion on revoke |
| §5.5 Normalisation (recurring credits/debits, categories) | P0 | Missing | Salary and EMIs are given directly in fixtures |
| §6.1 Crisis readiness score | P0 | Missing | `twin.ts` computes emergency-fund months and EMI-to-income, which can feed two components. `credit.ts` is a credit score, not readiness |
| §6.2 Coverage gap finder | P1 | Partial | `coverage.ts` applies room-rent cap, non-medical exclusions and deductible to a bill, citing clause 3.2. No city benchmarks, co-pay, sub-limits or waiting periods; works per bill, not per policy |
| §6.3 Family Circle | P0 | Missing | Policies list insured family members, but nobody can act for anyone else |
| §6.4 Emergency vault | P1 | Missing | Case document uploads (`POST /api/cases/:id/documents`, `GET /api/documents`) are unencrypted, not shareable |
| §6.5 EMI bounce predictor | P0 | Partial | `alerts.ts` + `calculateEmiShortfall` + `emi_shortfall.yaml` raise an alert within 7 days; `forecast.ts` projects daily balances. Shortfall = EMI − (balance − committed), not the §6.5 projection with recurring credits and median discretionary spend; no lead-time config; no "move from savings" option |
| §6.6 Fraud shield + Scam SOS | P1 | Partial | Unusual-debit alert (unrecognised device + first-time payee), `upi_fraud.yaml`, `payments.pause_upi`, `payments.open_dispute`. No 95th-percentile, burst, collect-request or night rules; no 1930 / cybercrime.gov.in flow |
| §6.7 Bill-shock alerts | P2 | Missing | |
| §6.8 Renewal guard | P1 | Partial | `twin.ts` lists policies renewing within 30 days; no 7/1-day alerts or grace-period warning |
| §6.9 Money SOS | P0 | Partial | Voice-first SOS (`MoneySos.tsx`), hospital journey, gap = max(bill − cover − pay now, 0). Pay now = balance − bills before salary (no safety buffer or user cap). No `acting_for_user_id`, no redeem-investments option on the spec's terms |
| §6.10 Cashless navigator | P1 | Missing | `hospital.request_cashless` (write) exists; no network-hospital search or pre-auth status |
| §6.11 Exact-gap credit | P0 | Exists | Exact-gap offer, KFS via `lending.get_kfs` before approval. Gap: affordability is free-cash-flow based with caps in `lending_offers.json`, not `config/rules/affordability.yaml` and not AA inflow |
| §6.12 Auto claim pack | P0 | Exists | `insurer.get_claim_checklist`, missing-document requests, `claim.submit`. Gap: Family Circle support |
| §6.13 Claim appeal assistant | P0 | Missing | |
| §6.14 Money-owed tracker | P0 | Partial | `failed_upi_refund.yaml` computes days late and ₹100/day after T+1 and raises a refund trace. Treats every failed UPI as T+1 (spec: merchant T+5); no `money_owed` table, daily job or closure on reversal |
| §6.15 Recovery plan | P2 | Missing | |
| §6.16 Live case timeline | P0 | Partial | SSE stream, not WebSocket; no family visibility or push notifications |
| §6.17 Consent dashboard | P0 | Partial | More > Consent management toggles standing consents (`GET/POST /api/consents`); no AA consent list or revoke-all |
| §6.17 "Why this?" | P0 | Exists | `WhyPlan.tsx`, `whyThisPlan()`, evidence view with sources |
| §6.17 Human Saathi | P0 | Exists | Specialist queue, claim/notes/review/resolve, Resolution Passport, low-confidence gate |
| §6.17 Hash-chained audit log | P0 | Missing | Audit log exists but is not chained |

## 7. Playbooks (§7) and MCP servers (§8)

**Playbooks.** v1 has `hospital_bill`, `failed_upi_refund`, `upi_fraud`, `emi_shortfall`, `term_life`,
`general_support`. The v1 schema uses `tools.read/write`, `engine`, `auditor`, `rules.facts`, `options` and `guidance`
rather than the §7 example's `context`/`rules`/`actions` keys. Missing: the new fields `acting_for`,
`family_scopes_required`, `aa_consent_template`, and the playbooks `family_hospital_sos`, `emi_stress` (closest:
`emi_shortfall`), `claim_appeal`, `fraud_sos` (closest: `upi_fraud`), `renewal_guard`.

**Servers.** v1 servers: `insurer`, `hospital` (contract `provider.v1`), `payments`, `lender`, `aa`, `crm`, `bureau`,
`knowledge`. Missing: `grievance`, `docs_vault`. v1 tool names use a `lending.` prefix on the `lender` server, and
some writes are named by action (`claim.submit`).

| Spec tool | v1 tool | Status |
|---|---|---|
| insurer.get_policy | insurer.get_policy | Exists |
| insurer.get_coverage | insurer.check_coverage | Partial (name, bill-based) |
| insurer.get_claim_requirements | insurer.get_claim_checklist | Partial (name) |
| insurer.get_claim_status, insurer.get_settlement_letter | none | Missing |
| insurer.submit_claim (W) | claim.submit | Partial (name) |
| insurer.submit_cashless_request (W) | hospital.request_cashless | Partial (name, server) |
| lender.get_offers, lender.get_kfs | lending.get_offers, lending.get_kfs | Partial (prefix) |
| lender.create_plan (W) | lending.submit_application | Partial (name) |
| lender.request_due_date_change (W) | lending.request_due_date_change | Partial (prefix) |
| lender.request_restructure (W) | none | Missing |
| provider_tpa.get_estimate, get_itemised_bill | hospital.get_bill | Partial (one tool, server name) |
| provider_tpa.search_network_hospitals, get_preauth_status | none | Missing |
| grievance.* | none | Missing |
| crm.create_ticket, crm.handoff_to_agent (W) | same | Exists |
| docs_vault.list_documents, get_document | none | Missing |
| knowledge.search_policy_clauses | knowledge.search_policy | Partial (name) |
| knowledge.get_playbook | knowledge.search_playbook | Partial (name) |
| knowledge.get_rule | none | Missing |
| Paytm create_link | payments.create_link | Exists (mock) |
| Paytm fetch_transaction | payments.get_transaction | Partial (name) |
| Paytm fetch_link, fetch_order_list, fetch_refund_list | none | Missing |

v1-only tools to keep: `payments.get_balance`, `payments.list_transactions`, `payments.raise_refund_trace`,
`payments.open_dispute`, `payments.pause_upi`, `hospital.get_documents`, `hospital.request_document`,
`lending.check_affordability`, `lending.get_loans`, `aa.*`, `bureau.*`, `knowledge.get_clause`,
`insurer.apply_term_plan`, and the in-Saathi identity tools. Renaming to the §8 names must keep the gateway allowlist,
playbook `tools` lists and tests in step.

## 8. API (§9), clients (§10), security (§11) and AI quality (§12)

All v1 endpoints are under `/api`.

| Spec area | Status | v1 endpoints |
|---|---|---|
| Auth (OTP request/verify, refresh) | Partial | `GET /auth/demo-users`, `POST /auth/login` (passcode), `GET /auth/me` |
| Me (`GET/PATCH /me`) | Partial | `GET /auth/me` only |
| AA, Family, Readiness, Appeals, Money owed, Fraud SOS, Vault, Hospitals, Dev | Missing | |
| Alerts | Partial | `GET /alerts`, `POST /alerts/:id/dismiss`, `POST /alerts/settings`; no `act` |
| Cases / SOS | Partial | `POST /chat`, `POST /cases/intake`, `GET /cases/:id`, `POST /cases/:id/documents`, `POST /cases/:id/actions/:actionId/approve`, `GET /cases/:id/events` (SSE), `POST /voice/transcribe` (not per case) |
| v1-only | Exists | conversations, goals, insights, twin, forecast, afford, credit, assets, evidence, passport, audit, support desk, partner callback, MCP catalog |

| Spec item | Status | Notes |
|---|---|---|
| §10 Flutter app | Missing | The web app has an "App" phone-frame mode and the §10 screens' web counterparts for SOS, timeline, consents and alerts |
| Design tokens | Partial | `apps/web/src/theme.ts` / `styles.css` have their own palette; check against §10 tokens in M6 |
| Languages en/hi/mr + Hinglish | Exists | 12 languages incl. Marathi; translation guard drops translations that change amounts |
| Application-level encryption | Missing | |
| PII tokenisation before LLM calls | Partial | `redaction.ts` removes contact identifiers; names, account and policy numbers are not tokenised |
| Prompt-injection handling | Partial | LLM outputs are zod-validated and numeric-guarded; inputs are not stripped of instructions |
| Security headers, CSP, CORS | Exists | `app.ts`, `vercel-build.mjs` |
| Structured logs, request IDs | Missing | `console.log` only |
| `LLMProvider` with 2 providers + fallback | Partial | OpenAI only for reasoning; Sarvam → OpenAI fallback for translation; no interface, no `config/llm.yaml`, no caching or budgets |
| `SpeechProvider` with mock | Partial | Sarvam adapter plus browser speech recognition fallback; no interface or fixture mock |
| Golden tests | Missing | Unit and API tests exist (109), not the §12 golden set |
| Strict extraction schemas, retry, handoff | Partial | zod schemas; failures fall back to the deterministic path, no retry-once |

## 9. M0 restructure: old path to new path

| Before | After |
|---|---|
| `server/` (`@saathi/server`) | `services/api/` (`@saathi/api`) |
| `frontend/` (`@saathi/frontend`) | `apps/web/` (`@saathi/web`) |
| `data/playbooks/*.yaml` | `playbooks/*.yaml` |
| `data/*.json` | `data/fixtures/*.json` |
| `docs/SAATHI_2.0_BUILD_SPEC.md` | `docs/SAATHI_2.0_SPEC.md` |
| (none) | `services/api/src/mcpServers.ts`: standalone host for the mock partner MCP servers |
| (none) | `infra/docker-compose.yml`, `infra/postgres/init/`, `Makefile`, `CHANGELOG.md`, §2 placeholder folders |

Runtime state (`data/saathi.sqlite3`) stays in `data/`; in the container it moved to `/app/var` so a volume never
hides the fixtures. `config.ts` now exposes `FIXTURES_DIR` and `PLAYBOOKS_DIR`; the Vercel bundle ships
`data/fixtures` and `playbooks` beside the function. The npm scripts (`dev`, `test`, `typecheck`, `build`, `start`,
`demo`, `reset`) work unchanged from the root.

**Planned home for each v1 module** (move when the module is next touched or ported, not before):

| v1 module (`services/api/src/…`) | Target |
|---|---|
| `decision.ts`, `hospitalDecision.ts`, `coverage.ts`, `afford.ts`, `credit.ts`, `playbooks/declarative.ts`, `playbooks/expressions.ts` | `core/decision` |
| `alerts.ts`, `forecast.ts`, `twin.ts`, `financialContext.ts`, `insights.ts` | `core/signals` |
| `agent/*`, `assistant/*`, `workflow.ts` | `core/orchestrator` |
| `mcp/gateway.ts`, `mcp/clients.ts`, `actions.ts`, `hashing.ts`, audit parts of `db.ts` | `core/gateway` |
| `mcp/servers.ts`, `mcp/tools.ts` (partner handlers), `routes/mcp.ts`, `mcpServers.ts` | `mcp_servers/*` |
| `integrations.ts` (OpenAI), `assistant/language.ts` | `integrations/llm` |
| `integrations.ts` (Sarvam STT/TTS) | `integrations/speech` |
| `payments.*` tool handlers, `partners.ts` | `integrations/payments` |
| `aa.*` tool handlers, `holdings.ts` | `integrations/aa` |
| `test/*` | `tests/unit`, `tests/integration` |

## 10. Open decisions and risks

1. **Backend language. Decided in M1: Python.** The 2.0 backend is a new FastAPI service (`services/saathi_api`)
   next to the v1 TypeScript API, which keeps running until each journey is ported. Options considered: keep TypeScript and update the `AGENTS.md` conventions (zod instead of
   Pydantic, Drizzle or Prisma or Kysely instead of SQLAlchemy/Alembic, node:test instead of pytest, eslint/tsc instead
   of ruff/mypy), or port to Python/FastAPI module by module behind the same HTTP and MCP contracts, with the TS API
   kept running until each journey's tests pass on the Python side. A port touches roughly 10,500 lines of server
   TypeScript and all 109 tests.
2. **Demo numbers.** §6.9 expects cover ₹1,10,000 / pay now ₹20,000 / gap ₹30,000 for Rahul and Baba; v1's Neha journey
   produces ₹55,000 / ₹10,000 / ₹15,000. Add Rahul as a new fixture in M1 and keep Neha so the v1 demo still passes.
3. **Timeline transport.** Keep SSE (works on Vercel, already in the web client) and add WebSocket for Flutter, or
   switch everything to WebSocket. Add an automated test for the stream either way.
4. **Vercel deployment.** It relies on SQLite in `/tmp`. Moving to Postgres (M1) needs a hosted Postgres for Vercel, or
   dropping Vercel for a container host.
5. **Tool renames (§8).** Renaming v1 tools to the spec names is a breaking change for playbooks, the gateway
   allowlist, the n8n contract and tests; do it in one step with aliases if external callers exist.

## 11. AGENTS.md rules: v1 compliance

| Rule | Status | Notes |
|---|---|---|
| 1. No LLM money maths | Exists | All amounts come from deterministic TS with unit tests; LLM output with unknown rupee amounts is discarded. Code lives in `services/api/src`, not `core/decision` |
| 2. Evidence on every number | Partial | Facts carry `source` + `ref` + `confidence`; no `observed_at` |
| 3. Commission never ranks | Partial | `rankOptions` sees only cost/risk/time/effort and decisions assert `commission_considered: false`; no test that fails when a commission field is passed in (§0.7) |
| 4. Consent first | Partial | Gateway requires case-purpose consent for reads; no AA consents, no deletion on revoke |
| 5. Family scopes at the gateway | Missing | |
| 6. Write tools need approval + idempotency key | Exists | Short-lived approval JWT bound to case, action, person and payload hash; `idempotency_key` per action; duplicate writes rejected |
| 7. Don't invent external APIs | Partial | Partners are clearly labelled simulations; Sarvam and OpenAI are called directly without provider interfaces or mocks |
| 8. Rules live in config | Missing | Score weights and confidence threshold in `decision.ts`; RBI T+1 and ₹100/day in `failed_upi_refund.yaml` and `mcp/tools.ts`; affordability caps in `data/fixtures/lending_offers.json` |
| 9. No secrets or real PII | Exists | `.env` ignored; synthetic fixtures; demo passcodes are documented as non-secret |
| 10. Don't break v1 | Exists | 109/109 tests pass after M0 |

## 12. v1 features M0 must not break, and what guards them

| Feature | Guarded by |
|---|---|
| Money SOS and hospital-bill playbook | `conversation.test.ts`, `cases.test.ts`, `decision.test.ts`, `coverage.test.ts`, `agent.test.ts` |
| Failed-UPI playbook | `playbooks.test.ts` (declarative journey end to end, inflated compensation rejected) |
| Decision engine | `decision.test.ts`, `emi.test.ts`, `copilot.test.ts`, `credit.test.ts` |
| MCP gateway and partner servers | `mcp.test.ts`, `actions.test.ts`, `playbooks.test.ts`; in M0 the whole suite also passed with every partner reached over HTTP through the standalone `mcp-mock` host |
| Live timeline | Partner callback timeline updates in `actions.test.ts`; **the SSE stream has no direct test** |

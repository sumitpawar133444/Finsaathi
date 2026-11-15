# Paytm Saathi 2.0 — Build Specification for Cursor

**Owner:** Team Swamit Labs (Sumit Pawar, Vedant Kolsure)
**Purpose:** Upgrade the existing Saathi v1 codebase (Mumbai-edition winner) to Saathi 2.0 — a money-emergency companion covering **Prepare → Detect → Respond → Recover**, with real Account Aggregator (AA) consent flows, Family Circle and a Flutter mobile app.
**How to use:** Put this file at `docs/SAATHI_2.0_SPEC.md` and the companion `AGENTS.md` at the repo root. Build **one milestone at a time** (Section 14). Each milestone has a ready-to-paste Cursor prompt.

---

## 0. Instructions to the AI coding agent (read first)

1. **Audit before you change.** Start by reading the existing repo and writing `docs/V1_AUDIT.md`: what exists, what maps to this spec, what's missing. Do not delete working v1 features (Money SOS, hospital-bill playbook, failed-UPI playbook, decision engine, MCP gateway, live timeline).
2. **Never let an LLM calculate money.** Every rupee figure comes from deterministic, unit-tested code in `core/decision` or `core/signals`. LLMs read, classify, extract and explain only.
3. **Every fact carries a source.** Any value shown to a user must store `source` (tool/document/clause), `source_ref` and `observed_at`.
4. **No real credentials in code.** Use `.env` + `.env.example`. Never commit secrets, real PII, or real bank data.
5. **Don't invent external APIs.** For Account Aggregator, Sarvam AI, Paytm MCP and LLM providers, build behind interfaces (`AAProvider`, `SpeechProvider`, `LLMProvider`, `PaymentsProvider`) with a working **mock** implementation first. Real adapters must follow the provider's official docs; mark anything unverified with `TODO(verify)`.
6. **Regulatory values are config, not code.** Timelines (RBI failed-transaction TATs, grievance timelines), affordability caps and score weights live in YAML under `config/rules/` with a `source` and `last_verified` field.
7. **Ranking never sees commission.** No partner payout, commission or margin field may be an input to option scoring. Add a test that fails if one is.
8. **Small PRs.** One milestone = one branch. Each milestone ends with passing tests and an updated `CHANGELOG.md`.

---

## 1. Product summary

| Stage | Promise | Features |
|---|---|---|
| **Prepare** | Be ready before it happens | Crisis readiness score · Coverage gap finder · Family Circle · Emergency vault |
| **Detect** | See it coming | EMI bounce predictor · Fraud shield + Scam SOS · Bill-shock alerts · Renewal guard |
| **Respond** | One plan in under 2 minutes | Money SOS (voice) · Cashless navigator · Exact-gap credit · Auto claim pack |
| **Recover** | Get back what you're owed | Claim appeal assistant · Money-owed tracker · Recovery plan · Live case timeline |

**Trust layer (everywhere):** consent dashboard, "why this?" explanations with evidence, Human Saathi handoff, hash-chained audit log.

**Channels:** Flutter app (Android + iOS) — primary; React web app; ops/partner console. WhatsApp and IVR are future (design APIs so they can plug in).

### 1.1 Priorities for the hackathon build

- **P0 (must demo):** AA consent flow (sandbox) + consent dashboard · Money SOS upgrade with Family Circle · EMI bounce predictor · Crisis readiness score · Claim appeal assistant · Money-owed tracker · Flutter app (home, SOS, consents, alerts, timeline).
- **P1 (should have):** Coverage gap finder · Fraud shield + Scam SOS · Cashless navigator · Renewal guard · Emergency vault.
- **P2 (nice to have):** Bill-shock alerts · Recovery plan · Partner console · Android home-screen widget polish · Marathi/Hindi UI strings complete.

---

## 2. Target repository structure

Restructure into a monorepo without breaking v1. Move code gradually; keep imports working.

```
saathi/
├─ AGENTS.md                      # rules for the AI coding agent
├─ docs/
│  ├─ SAATHI_2.0_SPEC.md          # this file
│  ├─ V1_AUDIT.md                 # generated in M0
│  └─ DEMO_SCRIPT.md              # generated in M8
├─ apps/
│  ├─ mobile/                     # Flutter app (NEW)
│  ├─ web/                        # React + TS (existing v1 UI, updated)
│  └─ console/                    # ops & partner console (P2)
├─ services/
│  └─ api/                        # FastAPI app: routers, auth, websockets
├─ core/
│  ├─ orchestrator/               # LangGraph graph + agents
│  ├─ decision/                   # deterministic money logic (gap, affordability, scoring)
│  ├─ signals/                    # NEW: cash-flow engine, predictors, readiness score
│  ├─ gateway/                    # MCP client pool, policy checks, audit
│  ├─ family/                     # NEW: Family Circle permissions
│  └─ recover/                    # NEW: appeals, money-owed tracker
├─ integrations/
│  ├─ aa/                         # NEW: AAProvider interface, mock + sandbox adapter
│  ├─ speech/                     # SpeechProvider (Sarvam AI + mock)
│  ├─ llm/                        # LLMProvider + router + fallbacks
│  └─ payments/                   # Paytm MCP client + mock
├─ mcp_servers/                   # FastMCP servers (mock partners)
│  ├─ insurer/  lender/  provider_tpa/  crm/  docs_vault/
│  ├─ grievance/                  # NEW
│  └─ knowledge/
├─ playbooks/                     # YAML playbooks
├─ config/
│  ├─ rules/                      # rbi_tat.yaml, affordability.yaml, readiness.yaml, grievance.yaml
│  └─ benchmarks/                 # city_hospital_costs.yaml
├─ data/
│  ├─ fixtures/                   # Rahul demo scenario (synthetic only)
│  └─ samples/                    # sample policy PDFs, bills, letters (synthetic)
├─ db/migrations/                 # Alembic
├─ tests/
│  ├─ unit/  integration/  golden/  e2e/
└─ infra/
   ├─ docker-compose.yml
   └─ github/workflows/ci.yml
```

---

## 3. Architecture (target)

```
Channels:  Flutter app · Web · (WhatsApp/IVR later) · Ops console
     │
API edge:  FastAPI · JWT auth (OTP login) · rate limiting · request IDs
     │
Saathi core
 ├─ Signals engine (NEW)      : AA data → features → alerts (deterministic, scheduled + on-demand)
 ├─ AI orchestrator           : LangGraph agents (Intake, Context, Analyst, Options, Action, Tracker, Explainer,
 │                              + NEW: Appeal drafter, Dispute agent, Fraud responder)
 ├─ Decision engine           : gap, affordability, readiness score, option scoring (no LLM)
 ├─ Family permissions (NEW)  : who may act on whose data, enforced at the gateway
 └─ Playbook registry         : YAML playbooks
     │
MCP gateway: allowlist per playbook · consent check · family-scope check · write approval · sanitiser · audit
     │
Integrations: AA provider (mock → licensed AA sandbox) · Paytm Payments MCP · mock MCP servers
     │
Data: PostgreSQL + pgvector · Redis (queues/streams) · object storage (encrypted) · audit ledger
```

---

## 4. Data model

Use PostgreSQL with Alembic migrations. All tables have `id (uuid)`, `created_at`, `updated_at`. Encrypt sensitive columns at the application layer (envelope encryption; key from env/KMS).

| Table | Key columns | Notes |
|---|---|---|
| `users` | phone (unique), name, language (`en`/`hi`/`mr`), dob, city | OTP login |
| `family_circles` | owner_user_id | One per owner |
| `family_members` | circle_id, member_user_id, relation, status (`invited/active/revoked`) | |
| `family_scopes` | member_id, scope, granted_at, expires_at | Scopes in §6.3 |
| `aa_consents` | user_id, provider, consent_handle, consent_id, status, purpose_code, fi_types[], data_range_from/to, data_life, frequency, expires_at, playbook | Mirrors consent artefact |
| `fi_snapshots` | consent_id, fip_id, fi_type, payload_encrypted, fetched_at, delete_after | Raw data, TTL-bound |
| `accounts` | user_id, fi_type, masked_number, fip_name, current_balance, as_of | Derived |
| `transactions` | account_id, txn_date, amount, type (`CREDIT/DEBIT`), mode, narration, counterparty, category, is_recurring, recurring_group_id | Derived |
| `policies` | user_id (policyholder), insurer, policy_number_masked, type, sum_insured, room_rent_cap_type, room_rent_cap_value, copay_pct, waiting_periods (jsonb), renewal_date, source | From AA or upload |
| `policy_clauses` | policy_id, clause_ref, text, embedding (vector) | RAG with citations |
| `cases` | user_id, acting_for_user_id (nullable), playbook, status, urgency, sentiment, summary | `acting_for_user_id` = Family Circle |
| `case_facts` | case_id, key, value (jsonb), source, source_ref, observed_at, confidence | Evidence |
| `case_options` | case_id, label, score, components (jsonb), flags[], evidence_refs[] | No commission fields |
| `approvals` | case_id, option_id, approved_by_user_id, method (`tap/otp/biometric`), signature, approved_at | |
| `actions` | case_id, tool, args_redacted, status, idempotency_key, result_ref | Write tools |
| `timeline_events` | case_id, type, title, detail, at | Drives live timeline |
| `alerts` | user_id, type, severity, title, body, data (jsonb), status (`new/seen/acted/dismissed`), due_at | Signals output |
| `readiness_scores` | user_id, score, components (jsonb), fixes (jsonb), computed_at | |
| `money_owed` | user_id, kind (`failed_upi_p2p/failed_upi_merchant/refund/claim_payout`), amount, txn_ref, txn_date, tat_deadline, compensation_due, status | |
| `appeals` | case_id, letter_doc_id, deducted_amount, reason_extracted, clause_refs[], grounds (jsonb), draft_text, stage (`insurer/bima_bharosa/ombudsman`), status, next_action_at | |
| `vault_documents` | user_id, owner_user_id, doc_type, storage_key, encrypted, tags[] | Emergency vault |
| `audit_log` | actor_user_id, on_behalf_of_user_id, action, tool, consent_id, case_id, payload_hash, prev_hash, hash | Hash-chained, append-only |

---

## 5. Account Aggregator integration (real data path)

### 5.1 Reality check (put this in the README too)
- An FIU must be an entity regulated by a financial sector regulator (RBI, SEBI, IRDAI or PFRDA). A startup either gets a licence or works with a regulated partner acting as FIU.
- **Hackathon:** integrate with a licensed AA's **sandbox** (for example Setu's AA sandbox, or another AA/TSP sandbox) using test FIPs and test accounts.
- **Production:** the same code, pointed at a regulated FIU partner's production credentials.

### 5.2 Interface (`integrations/aa/provider.py`)
```python
class AAProvider(Protocol):
    def create_consent(self, user_ref: str, request: ConsentRequest) -> ConsentHandle: ...
    def get_consent_status(self, handle: str) -> ConsentStatus: ...
    def revoke_consent(self, consent_id: str) -> None: ...
    def request_data(self, consent_id: str, date_from: date, date_to: date) -> SessionRef: ...
    def fetch_data(self, session: SessionRef) -> list[FIData]: ...  # decrypted, normalised
    def verify_webhook(self, headers: dict, body: bytes) -> WebhookEvent: ...
```
Implement `MockAAProvider` (returns Rahul/Baba fixtures, simulates async consent approval and webhooks) **first**, then `SandboxAAProvider` per the chosen provider's docs (`TODO(verify)` on every endpoint and field name).

### 5.3 Consent templates (per playbook, in `config/rules/aa_consents.yaml`)
| Template | FI types | Range | Fetch | Expiry | Used by |
|---|---|---|---|---|---|
| `cashflow_alerts` | Deposit accounts | last 12 months | periodic (daily) | 90 days | EMI predictor, readiness, bill shock, fraud shield |
| `emergency_once` | Deposit, insurance policies | last 6 months | one-time | 72 hours | Money SOS |
| `family_policy` | Insurance policies (owner's) | current | one-time | 72 hours | Family Circle SOS |
| `readiness_full` | Deposit, insurance, mutual funds | last 12 months | one-time | 30 days | Readiness score |

### 5.4 Flow
1. App calls `POST /aa/consents` with a template → backend creates consent via provider → returns redirect URL.
2. Flutter opens the AA consent screen in a WebView (or external browser if the provider requires) → user approves on the AA.
3. Provider webhook → `POST /aa/webhooks` → verify → update `aa_consents.status`.
4. Backend requests and fetches data → stores encrypted `fi_snapshots` with `delete_after = consent data_life` → runs `core/signals/normalise.py` → `accounts`, `transactions`, `policies`.
5. Revoke: `POST /aa/consents/{id}/revoke` → provider revoke → delete snapshots + derived rows tied to that consent → audit entry.

### 5.5 Normalisation
- Detect **recurring credits** (salary): same counterparty, amount within ±10%, day-of-month within ±3 days, ≥3 occurrences.
- Detect **recurring debits** (EMIs/NACH, rent, subscriptions) the same way; tag `mode = NACH/ACH` as EMI candidates.
- Categorise narration with rules first (regex dictionary in `config/rules/categories.yaml`), LLM only as fallback, and store `category_source`.

---

## 6. Feature specifications

Each feature: **story → logic → API → acceptance criteria.** Deterministic logic lives in `core/signals` or `core/decision` with unit tests.

### 6.1 Crisis readiness score (P0)
**Story:** As Rahul, I see one score (0–100) for how ready my family is for a money emergency, plus the top fixes.
**Logic** (`core/signals/readiness.py`, weights in `config/rules/readiness.yaml`):
| Component | Weight | Measure |
|---|---|---|
| Emergency fund | 30 | liquid balance ÷ avg monthly essential spend → months; 6+ months = full |
| Health cover adequacy | 30 | sum insured vs city benchmark; penalties for room-rent cap, co-pay, low sub-limits |
| Debt load | 20 | total EMIs ÷ avg monthly inflow; ≤30% full, ≥60% zero (linear) |
| Family preparedness | 10 | Family Circle set up, nominee details, vault docs present |
| Protection hygiene | 10 | active alert consents, renewal dates known, no lapsed policy |
Output: `score`, `components`, ordered `fixes` (each with estimated score gain).
**API:** `GET /readiness` · `POST /readiness/recompute`
**Done when:** fixture Rahul scores **62** with fixes "add a health top-up" and "build 1 more month of emergency fund"; unit tests cover every component boundary.

### 6.2 Coverage gap finder (P1)
**Logic:** extract policy terms (LLM extraction into a strict schema, every field cited to a clause) → compare with `config/benchmarks/city_hospital_costs.yaml` → flags: room-rent cap below city median room cost, co-pay > 0, disease sub-limits, waiting periods active, sum insured < benchmark.
**Done when:** Baba's fixture policy (₹3,00,000 sum insured, room rent capped at 1% = ₹3,000/day) produces a "room-rent cap" flag citing the clause, and the alert "Baba's policy: room-rent cap — consider a top-up".

### 6.3 Family Circle (P0)
**Story:** Baba (owner) adds Rahul as a trusted member. In an emergency Rahul raises SOS using Baba's policy. Baba sees everything and can revoke.
**Scopes** (`core/family/scopes.py`):
| Scope | Default | Meaning |
|---|---|---|
| `view_policy` | on | Read owner's policies and clauses |
| `raise_claim` | on | Start cases and submit claims for the owner |
| `track_case` | on | See timeline |
| `view_accounts` | **off** | See owner's bank data (needs separate AA consent by owner) |
| `move_owner_money` | **never** | Not grantable. Owner's money only moves with owner's OTP/approval |
**Flow:** invite → owner accepts with OTP on own phone (assisted mode: OTP read out on a call is acceptable for demo) → scopes stored with expiry → every gateway call checks `acting_for_user_id` + scope → every action is written to the owner's timeline and audit log.
**API:** `POST /family/invites` · `POST /family/invites/{id}/accept` · `GET /family` · `PATCH /family/members/{id}/scopes` · `DELETE /family/members/{id}`
**Done when:** a member without `raise_claim` gets 403 from the gateway; revocation takes effect immediately; owner's timeline shows member actions; tests for each scope.

### 6.4 Emergency vault (P1)
Encrypted store for policy PDFs, KYC (masked), prescriptions, discharge summaries, nominee details. Owner can share specific docs with Family Circle members. Offline copy on device (encrypted). **API:** CRUD `/vault/documents`, `POST /vault/documents/{id}/share`.

### 6.5 EMI bounce predictor (P0)
**Logic** (`core/signals/cashflow_forecast.py`):
1. Starting balance = latest balance of the debit account.
2. Project 14 days daily: + expected recurring credits (with their usual day ±3; use the **latest likely** date for safety) − expected recurring debits − baseline daily discretionary spend (median daily non-recurring debits over last 90 days).
3. For each upcoming EMI: if `projected_balance(due_date) < emi_amount + buffer` → shortfall = `emi_amount + buffer − projected_balance`.
4. Raise alert when lead time ≥ 3 days (configurable). Suggested actions, in order: move funds from another linked account (if balance allows), request due-date change from lender (Lender MCP `request_due_date_change` mock), pay partial EMI in advance.
**Done when:** fixture Rahul (EMI ₹14,200 on the 5th, salary usually on the 7th, projected balance ₹9,800 on the 5th) gets an alert on the 2nd: "EMI on 5th may bounce — move ₹4,400 from savings?" (buffer = 0 for the demo fixture, configurable). Tests for: no alert when salary arrives early, multiple EMIs, missing data.

### 6.6 Fraud shield + Scam SOS (P1)
**Signals** (rules in `config/rules/fraud.yaml`): new payee + amount above the user's 95th percentile; ≥3 debits within 10 minutes; collect requests from unknown handles; debits between 00:00–05:00 above threshold.
**Scam SOS (one tap):** (1) guide/deep-link to block UPI and cards — call the partner API if one exists, otherwise show bank-specific steps; (2) prompt to call 1930 and pre-fill a report summary for cybercrime.gov.in; (3) draft a bank dispute with transaction references; (4) open a case with timeline.
**Honesty rule:** the app must never claim it blocked something unless a partner API confirmed it.

### 6.7 Bill-shock alerts (P2)
Flag a bill or recurring debit > 1.5× its 3-month median, and new subscriptions. Suggest split payment or autopay plan.

### 6.8 Renewal guard (P1)
From `policies.renewal_date`: alerts at 30, 7 and 1 day(s); after expiry, a "grace period" warning (period from config, `TODO(verify)` per insurer).

### 6.9 Money SOS upgrade (P0)
Existing v1 flow plus:
- `acting_for_user_id` support (Family Circle).
- Voice in English, Hindi, Hinglish and Marathi (Sarvam AI via `SpeechProvider`; mock returns fixture transcript).
- **Pay-now calculation** (deterministic): `pay_now = max(0, liquid_balance − obligations_next_14_days − safety_buffer)`, capped by user preference.
- **Gap:** `gap = max(0, estimate − approved_cover − pay_now)`.
- Options: claim + gap plan, full loan, redeem investments (show exit load/tax note as text only, no advice), pay later — scored by existing scorer.
**Done when:** fixture produces cashless ₹1,10,000 · pay now ₹20,000 · gap ₹30,000 · recommended "Claim + ₹30K plan" · "₹1.3 lakh less borrowed" — every figure has evidence refs.

### 6.10 Cashless navigator (P1)
Find network hospitals for the user's policy near a location (mock Provider/TPA MCP `search_network_hospitals(policy_id, lat, lng)`), show cashless availability, and track pre-authorisation status (`get_preauth_status`).

### 6.11 Exact-gap credit (P0, existing)
Keep v1. Add: affordability from AA cash-flow — `new_emi ≤ cap × (avg_monthly_inflow) − existing_emis` with `cap` in `config/rules/affordability.yaml` (default 0.5, internal policy, not a regulatory number). Always show the Key Fact Statement returned by Lender MCP `get_kfs` before approval.

### 6.12 Auto claim pack (P0, existing)
Keep v1. Add Family Circle support and a checklist driven by insurer MCP `get_claim_requirements`.

### 6.13 Claim appeal assistant (P0)
**Story:** The insurer deducts ₹18,000 citing room category. Saathi reads the letter, finds the clause, drafts a cited appeal and tracks escalation.
**Pipeline** (`core/recover/appeals.py`):
1. OCR the letter → LLM extracts into schema `{deducted_amount, reason_text, clauses_cited[], claim_number, date}` (each field with source span).
2. Retrieve the cited clause(s) from `policy_clauses` + relevant case facts (bill lines, hospital notes).
3. Grounds checker (rules + LLM classification, human-readable): e.g. "room upgrade not by patient's choice (hospital record)", "clause not applicable to item", "document missing — can be supplied".
4. Draft appeal from a template; LLM fills prose **only** from extracted facts; every claim in the draft must reference a fact ID. Reject drafts with uncited numbers.
5. Escalation ladder from `config/rules/grievance.yaml`: insurer grievance officer → IRDAI Bima Bharosa → Insurance Ombudsman, each with `wait_days` (`TODO(verify)` current timelines) and a reminder job.
6. User reviews and sends (email/portal link). Saathi never sends without approval.
**Done when:** fixture letter → draft citing policy §4.2 and the hospital record, amount ₹18,000, stage "insurer", reminder scheduled.

### 6.14 Money-owed tracker (P0)
**Logic** (`core/recover/money_owed.py`, rules in `config/rules/rbi_tat.yaml`):
```yaml
# source: RBI circular "Harmonisation of TAT and customer compensation for failed transactions" (2019)
# last_verified: <fill in>   # TODO(verify) before launch — check calendar vs working days
upi_p2p_debited_not_credited:   { tat_days: 1, compensation_per_day_inr: 100 }
upi_merchant_debited_not_confirmed: { tat_days: 5, compensation_per_day_inr: 100 }
card_online_debited_not_confirmed:  { tat_days: 5, compensation_per_day_inr: 100 }
imps_debited_not_credited:      { tat_days: 1, compensation_per_day_inr: 100 }
```
Detect debit without matching success (Paytm MCP `fetch_transaction` status / bank narration patterns) → create `money_owed` row → `tat_deadline = txn_date + tat_days` → daily job computes `compensation_due` → offer "raise dispute" with pre-filled details → close on reversal credit detected in AA data.
**Done when:** fixture ₹20,000 merchant UPI to the hospital shows deadline T+5 and compensation accrues from day 6 in tests.

### 6.15 Recovery plan (P2)
After case close: plan to rebuild emergency fund (monthly amount from cash-flow surplus), option to prepay the gap plan, readiness score re-check in 30 days.

### 6.16 Live case timeline (P0, existing)
Keep v1 WebSocket timeline. Add: family members see the owner's case events per scope; push notification per major event.

### 6.17 Trust layer (P0)
- **Consent dashboard:** list every AA consent (purpose, data, expiry, used by which playbook), revoke one or all.
- **"Why this?"** on every recommendation: score components + evidence links.
- **Human Saathi:** handoff when confidence < threshold, distress high, or user asks; creates a console ticket with the full case.
- **Audit log:** hash chain `hash = sha256(prev_hash + canonical_json(entry))`; daily verification job; test that tampering is detected.

---

## 7. Playbooks (YAML)

Add/extend in `playbooks/`. Schema stays as v1 (triggers, context tools, rules, options, actions, exit). New fields: `family_scopes_required`, `aa_consent_template`.

```yaml
playbook: family_hospital_sos
triggers: [sos_voice, sos_text, intent:medical]
acting_for: allowed                 # Family Circle
family_scopes_required: [view_policy, raise_claim]
aa_consent_template: family_policy
context:
  - insurer.get_policy
  - insurer.get_coverage
  - provider.get_estimate
  - aa.fetch_fi_data               # acting user's own accounts for pay_now
rules: [coverage_v2, room_rent_cap, affordability]
options: [claim_only, claim_plus_plan, full_loan, redeem_investments, pay_later]
actions:                            # write tools — need approval
  - insurer.submit_cashless_request
  - lender.create_plan
  - paytm.create_link
exit: preauth_approved AND (gap_funded OR gap_zero)
```

Also create: `emi_stress.yaml`, `failed_upi_refund.yaml` (update v1), `claim_appeal.yaml`, `fraud_sos.yaml`, `renewal_guard.yaml`.

---

## 8. MCP servers (mock, same contract as production)

| Server | Tools (W = write, needs approval) |
|---|---|
| `insurer` | get_policy, get_coverage, get_claim_requirements, get_claim_status, submit_claim W, submit_cashless_request W, get_settlement_letter |
| `lender` | get_offers, get_kfs, create_plan W, request_due_date_change W, request_restructure W |
| `provider_tpa` | get_estimate, get_itemised_bill, search_network_hospitals, get_preauth_status |
| `grievance` (NEW) | submit_insurer_grievance W, get_grievance_status, get_escalation_options |
| `crm` | create_ticket W, handoff_to_agent W |
| `docs_vault` | list_documents, get_document |
| `knowledge` | search_policy_clauses, get_playbook, get_rule |
| Paytm Payments MCP | Use the official server where credentials exist; otherwise a mock with the same tool names (create_link, fetch_link, fetch_transaction, fetch_order_list, fetch_refund_list) |

Gateway additions: family-scope check, consent-template check, `acting_for_user_id` propagated to every audit entry.

---

## 9. Backend API (FastAPI)

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/otp/request` · `POST /auth/otp/verify` (mock OTP `123456` in dev only) · `POST /auth/refresh` |
| Me | `GET /me` · `PATCH /me` (language, city) |
| AA | `POST /aa/consents` · `GET /aa/consents` · `POST /aa/consents/{id}/revoke` · `POST /aa/webhooks` |
| Family | see §6.3 |
| Readiness | `GET /readiness` · `POST /readiness/recompute` |
| Alerts | `GET /alerts` · `POST /alerts/{id}/act` · `POST /alerts/{id}/dismiss` |
| Cases / SOS | `POST /cases` (text, `acting_for_user_id?`) · `POST /cases/{id}/voice` (audio upload) · `POST /cases/{id}/documents` · `GET /cases/{id}` · `POST /cases/{id}/approve` · `WS /ws/cases/{id}` |
| Appeals | `POST /appeals` (letter upload) · `GET /appeals/{id}` · `POST /appeals/{id}/approve-send` |
| Money owed | `GET /money-owed` · `POST /money-owed/{id}/raise` |
| Fraud | `POST /fraud/sos` |
| Vault | `GET/POST/DELETE /vault/documents` · `POST /vault/documents/{id}/share` |
| Hospitals | `GET /hospitals/network?lat&lng&policy_id` |
| Dev only | `POST /dev/seed/rahul` · `POST /dev/signals/run` · `POST /dev/time-travel?date=` (fixture clock) |

Use Pydantic schemas shared via OpenAPI; generate a Dart client for Flutter (`openapi-generator` or hand-written `dio` client).

---

## 10. Flutter app (`apps/mobile`)

**Stack:** Flutter (stable), Dart, `flutter_riverpod`, `go_router`, `dio`, `flutter_secure_storage`, `local_auth`, `firebase_messaging`, `webview_flutter`, `image_picker`, `record` (audio), `home_widget` (Android widget), `intl` + ARB localisation (`en`, `hi`, `mr`).

**Screens:**
1. Onboarding: language → phone OTP → city → "link accounts" (AA consent) → optional Family Circle.
2. **Home:** greeting, readiness score card, big **Money SOS** button (hold to speak), "For you" alerts.
3. **SOS:** voice/text/photo input → acting-for selector (self / family member) → live analysis states → plan card (cover / pay now / gap) → options compare → approve (biometric) → timeline.
4. Alerts: list + detail with actions.
5. Consents: "Your data, your switch" list with toggles, revoke all.
6. Family Circle: members, scopes, invite, accept (owner OTP).
7. Recover: appeals list/detail (draft review), money-owed list.
8. Vault: documents (offline encrypted copies).
9. Case timeline (WebSocket).
10. Settings: language, biometric lock, Human Saathi contact.

**Design tokens** (match the decks): navy `#0A1F44`, cyan `#00B8F0`, cyan-dark `#0077C8`, amber `#F59E0B`, green `#12A150`, red `#D93A3F`, card `#F2F6FB`. Rupee formatting with Indian grouping (`₹1,60,000`).

**Requirements:** biometric lock on app open and on approvals; no sensitive data in logs or screenshots (secure flag on sensitive screens, Android); certificate pinning in production builds; works on 2 GB RAM Android devices; large-text and screen-reader friendly; graceful offline mode (show cached case and vault).

**Android widget:** one-tap "Money SOS" opens the SOS screen with mic ready. iOS widget is optional (WidgetKit, separate Swift target).

---

## 11. Security, privacy and compliance

- **DPDP:** clear consent notices per purpose, purpose limitation, data deletion on revoke or expiry, user data export/delete endpoints.
- **Data residency:** host databases and storage in an India region for production.
- **Encryption:** TLS everywhere; application-level encryption for FI data, policies and documents; keys from env/KMS, never in code.
- **PII to LLMs:** tokenise names, phone, account and policy numbers before any LLM call; map back after.
- **Prompt injection:** treat OCR text, tool outputs and letters as data; strip instructions; schema-validate all LLM outputs.
- **AuthZ:** every endpoint checks user + family scopes; write tools require a fresh approval record.
- **Mobile:** follow OWASP MASVS basics (secure storage, no hard-coded secrets, pinning, obfuscation in release).
- **Logging:** structured logs with request IDs; no PII; audit log separate and hash-chained.

---

## 12. AI quality and evaluation

- `LLMProvider` with at least two providers + fallback; per-task model config in `config/llm.yaml`; response caching for identical extraction calls; token/cost budget per case.
- **Golden tests** in `tests/golden/`: Rahul SOS, Family SOS, EMI alert, appeal letter, failed UPI, fraud SOS. Each asserts the deterministic numbers exactly and checks explanations for: 100% of ₹ figures traced to evidence, no uncited numbers, correct language.
- Extraction schemas are strict (Pydantic); on validation failure retry once, then hand off to human.

---

## 13. Demo fixtures — "Rahul" scenario (synthetic data only)

Seed via `POST /dev/seed/rahul`. Fixture clock lets the demo jump in time.

| Item | Value |
|---|---|
| Rahul | 32, Hinjewadi, language Hinglish |
| Salary account | balance pattern giving projected ₹9,800 on the 5th; salary ₹92,000 usually credited on the 7th |
| Savings account | ₹60,000 (source of the ₹4,400 move) |
| EMI | ₹14,200 via NACH on the 5th |
| Baba | 72, owner of health policy; Family Circle with Rahul (`view_policy`, `raise_claim`, `track_case`) |
| Baba's policy | sum insured ₹3,00,000; room rent capped at 1% of SI (₹3,000/day); clause §4.2 |
| Surgery estimate | ₹1,60,000; cashless approved ₹1,10,000; Rahul pays now ₹20,000; gap ₹30,000 |
| After discharge | final bill ₹1,72,000; ₹18,000 deducted citing room category; hospital record notes requested room unavailable |
| Failed payment | ₹20,000 merchant UPI to hospital debited, not confirmed |
| Readiness | 62/100 before fixes |

**Demo order (`docs/DEMO_SCRIPT.md`):** time-travel to the 2nd → EMI alert → coverage-gap alert → set up Family Circle → time-travel to 2:10 AM → Family SOS → approve → time-travel +14 days → appeal draft → money-owed tracker → consent dashboard → revoke.

---

## 14. Milestones and Cursor prompts

Run them in order. After each: tests green, `CHANGELOG.md` updated, demo still works.

**M0 — Audit and restructure**
> Read `docs/SAATHI_2.0_SPEC.md` and `AGENTS.md`. Audit the current repo and write `docs/V1_AUDIT.md` mapping existing code to the spec (exists / partial / missing). Then restructure into the monorepo layout in §2 without breaking any v1 feature. Add `docker-compose.yml` (Postgres+pgvector, Redis, API, mock MCP servers), `.env.example`, Makefile targets (`make dev`, `make test`, `make seed`). Don't implement new features yet.

**M1 — Data model and fixtures**
> Implement the data model in §4 with Alembic migrations, application-level encryption helpers, and the hash-chained audit log with a tamper test. Create synthetic fixtures for the Rahul scenario in §13 and `POST /dev/seed/rahul` plus a fixture clock (`/dev/time-travel`).

**M2 — Account Aggregator**
> Implement §5: the `AAProvider` interface, a full `MockAAProvider` (async approval + webhooks), consent templates, the consent API, normalisation (recurring credit/debit detection, categories) and revoke-with-deletion. Then scaffold `SandboxAAProvider` for [CHOSEN PROVIDER] following its official docs, marking unverified fields `TODO(verify)`. Unit + integration tests.

**M3 — Signals engine**
> Implement §6.1 readiness score, §6.2 coverage gap finder, §6.5 EMI bounce predictor and §6.8 renewal guard in `core/signals`, all deterministic with config in `config/rules/`. Add a scheduler job and `GET /alerts`. Tests must reproduce the fixture numbers exactly (score 62, shortfall ₹4,400).

**M4 — Family Circle**
> Implement §6.3: invites, owner OTP acceptance, scopes with expiry, gateway enforcement via `acting_for_user_id`, owner timeline visibility, revocation. Update Money SOS (§6.9) and the `family_hospital_sos` playbook (§7). Tests for every scope and the 403 path. Fixture must produce cover ₹1,10,000 / pay now ₹20,000 / gap ₹30,000.

**M5 — Recover**
> Implement §6.13 claim appeal assistant (with the `grievance` mock MCP server) and §6.14 money-owed tracker with `config/rules/rbi_tat.yaml`. Drafts must reject uncited numbers. Reminder jobs for escalation and TAT deadlines. Golden tests for the fixture letter and failed UPI.

**M6 — Flutter app**
> Create `apps/mobile` per §10: onboarding, home, SOS (voice/text/photo, acting-for selector, plan, approve with biometrics), alerts, consents (WebView AA flow), Family Circle, recover, vault, timeline (WebSocket), settings, `en/hi/mr` strings, design tokens, Android home-screen widget. Generate or write a typed API client. Widget tests for key screens.

**M7 — P1 features**
> Implement §6.6 fraud shield + Scam SOS (honest about what was actually blocked), §6.10 cashless navigator, §6.4 emergency vault (with offline encrypted copies in the app), and §6.7 bill-shock alerts.

**M8 — Hardening and demo**
> Apply §11 security items and §12 evals; add OpenTelemetry tracing, structured logging, Sentry hooks; GitHub Actions CI (lint, type-check, tests, Flutter build); production Dockerfiles; write `docs/DEMO_SCRIPT.md` for §13 and make the full demo run offline with mocks in under 6 minutes.

---

## 15. Definition of done (2.0)

- [ ] All v1 demos still pass.
- [ ] Rahul demo runs end to end on the Flutter app with the fixture clock, with mocks only and no network dependency.
- [ ] AA consent flow works against the chosen AA sandbox (or is clearly switched to mock with one env flag).
- [ ] Every ₹ figure in the UI has evidence; golden tests verify 100% traceability.
- [ ] No commission field reaches the scorer (test enforced).
- [ ] Family scopes enforced at the gateway; revocation immediate.
- [ ] Consent revoke deletes data tied to that consent.
- [ ] Audit chain verification passes; tamper test fails as expected.
- [ ] CI green; no secrets in repo; `.env.example` complete.

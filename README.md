# Paytm Saathi

Your AI companion for everyday financial decisions and emergencies. Tell Saathi what happened or what you want to achieve: a hospital bill, a payment you don't recognise, an EMI due before payday, a purchase, or a savings goal. Saathi asks only for what it still needs, works out the numbers from what you said, your documents, and your account records, compares practical options, and prepares the next step. Nothing happens to your money until you approve it.

**Stack:** React + TypeScript (Vite) frontend, Node.js + Express + TypeScript backend, a **LangGraph.js** agent graph, SQLite (built into Node), an MCP tool gateway over simulated partner servers, and optional OpenAI, Sarvam, and n8n.

## Prerequisites

- Node.js 22.13 or newer (Node 24 recommended). No Python is required.

## Run it

From the repository root in PowerShell:

```powershell
npm install
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm run dev
```

- Web app: http://localhost:5173 (Vite proxies `/api` to the backend)
- API: http://127.0.0.1:8000/api/health

`npm run dev` restarts the API when server files change. To serve a production build with no file watcher, run `npm run demo` (builds the frontend, then serves everything on http://127.0.0.1:8000). `npm run reset` clears saved conversations, goals, and preferences.

Container: `docker build -t paytm-saathi .`, then `docker run -p 8000:8000 -e JWT_SECRET_KEY=<32+ random chars> paytm-saathi`. Mount a volume on `/app/var` to keep conversations across restarts.

Other commands: `npm test` runs the backend suite (node:test + supertest), `npm run typecheck` checks both projects, `npm run build` builds the frontend, and `npm run mcp` serves only the simulated partner MCP servers (set `PORT`, for example `8100`).

### Docker stack and Makefile

`infra/docker-compose.yml` runs the API with the built web app (http://localhost:8000), the simulated partner MCP servers as a separate `mcp-mock` container (http://localhost:8100/mcp/<server>, which the API reaches over MCP exactly as it would a real partner), PostgreSQL 16 with pgvector, and Redis 7. v1 still keeps its state in SQLite; Postgres and Redis are there for the 2.0 milestones. Needs Docker Compose 2.24 or newer.

| Target | What it does |
| --- | --- |
| `make dev` | Creates `.env` from `.env.example` if missing, then builds and starts the Docker stack |
| `make dev-local` | `npm run dev`: hot reload, no Docker, partners in-process |
| `make test` | Typechecks both projects and runs the test suite |
| `make seed` | Resets the Docker stack's saved state to the bundled synthetic fixtures (`make seed-local` for `dev-local`) |
| `make down` | Stops the stack (`make down V=1` also deletes its volumes) |

On Windows without `make`, use the npm scripts above, or `docker compose -f infra/docker-compose.yml --env-file .env up --build`.

### Saathi 2.0 API (Python)

The 2.0 backend is a FastAPI service in `services/saathi_api`, built next to v1 and taking over journeys milestone by milestone. It needs Python 3.11+; `make install-py` creates `.venv` and installs it with the dev tools.

- **Data model:** `db/models.py` (spec §4) with Alembic migrations in `db/migrations`. Postgres with pgvector in Docker; without `DATABASE_URL` it uses `data/saathi2.sqlite3`. `make migrate` applies migrations.
- **Encryption:** `core/security/encryption.py` seals sensitive columns (phone, name, date of birth, raw Account Aggregator payloads, transaction narrations and counterparties, settlement letters and appeal drafts) with AES-256-GCM envelope encryption. Keys come from `SAATHI_ENCRYPTION_KEYS`; phone lookups use an HMAC blind index.
- **Audit log:** `core/gateway/audit.py` appends hash-chained entries (`hash = sha256(prev_hash + canonical_json(entry))`); the database also refuses updates and deletes on `audit_log`. `GET /dev/audit/verify` checks the chain.
- **Demo scenario:** `data/fixtures/rahul/scenario.json` (synthetic). `POST /dev/seed/rahul` loads it (`?family_circle=false` leaves Baba's Family Circle to set up live); `make seed-local` does the same without a server.
- **Coach demo persona "Priya" (synthetic, docs/COACH_BUILD_PLAN.md §5):** `POST /dev/seed/priya` creates Priya Sharma with her goals (Goa trip, Mar 2027; home down payment, Dec 2029) and imports her statements from `data/fixtures/priya` (written by `scripts/make_priya_fixtures.py`). `?stage=start` (default: a 12-month HDFC PDF, an SBI CSV and 20 SMS on 5 Nov 2026, and her budget plan), `mid_month` (also the SMS to 15 Nov: travel to `2026-11-16` and run `POST /dev/signals/run` for the "Shopping is at 140% of its pace" nudge), `month_end` (also the November statement: travel to `2026-12-01` for "Your November 2026 review is ready" and `GET /reviews/2026-11`), or `none` (Priya and her goals only). **Sign in as `+910000000301` with code `123456`** (outside production). `scripts/coach_demo_run.py` plays the whole story offline and checks every figure.
- **Coach nudges and reviews (C8, C9):** the daily job adds `budget_drift` and `goal_slip` nudges (pace rules and the one-a-week policy in `config/rules/budget.yaml`) and `monthly_review_ready` on the 1st. `GET /reviews`, `GET /reviews/{yyyy-mm}` and `GET /reviews/{yyyy-mm}/print` (a self-contained page for Save as PDF). Reviews, planner results and investment answers carry the `disclosure` from `config/coach/policy.yaml`.
- **Sign-in (spec §9):** `POST /auth/otp/request` (`{"phone": "+91XXXXXXXXXX"}`; a new number gets an empty profile), `POST /auth/otp/verify` (returns a 15-minute JWT access token and a refresh token; a wrong code is 400 `otp_wrong` with `attempts_left`, and the fifth wrong code in a row locks the number for 10 minutes with 429 `otp_locked` and `Retry-After`, even across new codes; limits in `config/rules/auth.yaml`), `POST /auth/refresh` (rotates; replaying an old refresh token signs the user out everywhere), `POST /auth/logout`, `GET /me`, `PATCH /me` (name, language, city). Clients send `Authorization: Bearer <token>`. Outside production the code is `123456`, and tests and dev tools may instead send `X-Saathi-User: <user id from the seed>`; production ignores that header and needs `SAATHI_JWT_SECRET`.
- **Fixture clock:** `POST /dev/time-travel?date=2026-12-02` (09:00 IST that day), `?date=2026-12-09T02:10&freeze=true`, `GET /dev/clock`, `DELETE /dev/time-travel` to return to real time. The `/dev` routes do not exist when `SAATHI_ENV=production`.

- **Account Aggregator (spec §5):** `integrations/aa` defines `AAProvider` with two adapters. `MockAAProvider` serves the synthetic fixture and behaves like an AA: consent requests start PENDING, the user approves on a consent screen (`/mock-aa/consents/<handle>`, opened from the `redirect_url`), and signed webhooks then drive the data fetch. `SandboxAAProvider` targets Setu's FIU sandbox (`AA_PROVIDER=setu`); it follows Setu's public docs and is not yet tested against the live sandbox (see `TODO(verify)` in `integrations/aa/setu.py`). Consent templates live in `config/rules/aa_consents.yaml`.
- **Consent API:** `GET /aa/templates`, `POST /aa/consents` (`{"template": "cashflow_alerts"}`), `GET /aa/consents` (with the data held under each), `POST /aa/consents/{id}/revoke`, `POST /aa/consents/revoke-all`, `POST /aa/webhooks`. Revoking deletes every snapshot, account, transaction and policy fetched under the consent.
- **Normalisation:** `core/signals/normalise.py` categorises narrations with `config/rules/categories.yaml` and flags monthly recurring credits and debits per `config/rules/recurring.yaml`.

- **Signals (spec §6.1, 6.2, 6.5, 6.8):** deterministic engines in `core/signals` with rules in `config/rules/` (`readiness.yaml`, `emi_predictor.yaml`, `coverage.yaml`, `renewal.yaml`) and city benchmarks in `config/benchmarks/`: the crisis readiness score, the coverage gap finder (each flag cites its policy clause), the 14-day EMI bounce predictor and the renewal guard. A scheduler in the API runs the job once per fixture-clock day (so time travel triggers it within `SIGNALS_TICK_SECONDS`); `POST /dev/signals/run` runs it now. Results: `GET /alerts` (plus `POST /alerts/{id}/act` and `/dismiss`), `GET /readiness`, `POST /readiness/recompute`, and `GET /cashflow` (the EMI predictor's day-by-day 14-day balance for each account with an EMI, from data shared for that purpose only). Every figure in an alert carries its source in `data.facts`.

- **Family Circle (spec §6.3):** `POST /family/invites` (the member asks; a code goes to the owner's phone), `POST /family/invites/{id}/accept` (the owner enters the code, or reads it to the member on a call), `GET /family`, `PATCH /family/members/{id}/scopes`, `DELETE /family/members/{id}`. Scopes expire (`config/rules/family.yaml`); `move_owner_money` can never be granted. Outside production the code is always `123456` and nothing is sent; production needs an SMS sender (not built).
- **Gateway and Money SOS (spec §6.9, §7, §8):** every tool call goes through `core/gateway` (playbook allowlist, strict inputs, Family Circle scope via the case's `acting_for_user_id`, AA consent, fresh approval and idempotency key for writes, audit naming whose behalf it was). Mock partners live in `mcp_servers/` with the playbook's tool names, called in-process for now. `POST /cases` (`{"text": ..., "acting_for_user_id": ...}`) plans a hospital SOS from `playbooks/v2/family_hospital_sos.yaml` (without a bank account linked for Money SOS, nothing is fetched: pay now is ₹0 with that reason recorded, and the loan affordability check is marked "not checked"); `GET /cases/{id}` shows the plan, every figure's evidence and the timeline (the owner and members with `track_case` can see it); `POST /cases/{id}/approve` carries out the chosen option.
- **Voice (M15):** `POST /speech/transcribe` (multipart `audio` up to 5 MB and 30 seconds, optional `language_hint` en/hi/mr/hinglish, `consent_to_process_voice`; returns `text`, `language`, `provider` and the detected `language_code`); the user confirms the text before `POST /cases`. `POST /speech/speak` (`{"text", "language", "consent_to_process_voice"}`, at most 1,500 characters) returns the audio (`audio/wav` by default, `Cache-Control: no-store`). `integrations/speech` has a `SpeechProvider` and a `SpeechSynthesizer`, each with a mock (the fixture transcript; a short silent WAV) and a Sarvam AI adapter (`integrations/speech/sarvam.py`: Saaras speech to text with language auto-detection, Bulbul text to speech, built from Sarvam's API reference; retries only rate limits, 5xx and unreachable servers). `SPEECH_PROVIDER=sarvam` needs `SARVAM_API_KEY` (the API will not start without it) and production refuses the mock. With Sarvam, a request without `consent_to_process_voice=true` gets 403 `voice_consent_required`; the apps ask once, explaining that the audio or text goes to Sarvam AI and that Saathi doesn't store it, remember the answer on the device, and Settings withdraws it. No audio is stored; each call is audited (who, purpose, provider, size, never the content). Read-aloud is for text the user can already see: it is capped, rate-limited per user (`speech_transcribe_per_user`, `speech_speak_per_user` in `config/rules/rate_limits.yaml`), and emails, UPI handles, Aadhaar- and PAN-like numbers are dropped before the text leaves. `scripts/sarvam_smoke.py` is a by-hand check against the real service (two paid requests; prints status codes and the transcript, never the key); tests never call Sarvam and force `SPEECH_PROVIDER=mock`.
- **Photos and the live timeline:** `POST /cases/{id}/documents` stores a JPEG, PNG or PDF (checked by its bytes, not just its declared type) encrypted in the owner's vault and notes it on the timeline. `WS /ws/cases/{id}` sends the case and then every change, and re-checks permission on each poll, so removing `track_case` cuts a member off at once.
- **Fraud shield and Scam SOS (spec §6.6):** the daily job and `GET /fraud/suspicious` check recent Paytm payments and collect requests against the user's own UPI history (rules in `config/rules/fraud.yaml`): a new payee above the user's 95th percentile, 3 or more debits within 10 minutes, debits between midnight and 5 AM above ₹2,000, and collect requests from handles the user has never paid. `POST /fraud/sos` (one tap, with a fresh approval) asks each linked bank's blocking API to block UPI and cards, opens a case, pre-fills the report for the 1930 helpline and cybercrime.gov.in, and drafts a cited bank dispute. Saathi says "blocked" only when a bank returned its own confirmation reference; everything else is shown as NOT blocked, with that bank's steps. The bank API is a mock (`mcp_servers/bank_controls`): in the fixture, Demo Savings Bank confirms blocks and Demo Salary Bank has no API.
- **Bill shock (spec §6.7):** the daily job flags a bill that is at least 1.5× the median of the payee's last 3 bills (and ₹1,000 more), and subscriptions first paid in the last 45 days, with split-payment and autopay suggestions (`config/rules/bill_shock.yaml`). In the fixture, November's ₹38,000 card bill raises "Credit card bill of ₹38,000 is 1.6× your usual ₹24,000" on 2 Dec.
- **Cashless navigator (spec §6.10):** `GET /policies` lists the policies the user may search with (their own, and Family Circle owners' with `view_policy`); `GET /hospitals/network?policy_id=&lat=&lng=` returns network hospitals, cashless first and nearest first, through the gateway (so `view_policy` is enforced there). Without a location it searches from the user's city centre (`config/benchmarks/city_centroids.yaml`); locations are rounded to about 100 m before any tool call. `GET /cases/{id}/preauth` reports where a case's cashless pre-authorisation stands.
- **Emergency vault (spec §6.4):** `GET/POST /vault/documents`, `GET /vault/documents/{id}` and `/content`, `DELETE /vault/documents/{id}`, `POST /vault/documents/{id}/share` and `DELETE /vault/documents/{id}/share/{member}`. Files are encrypted at rest (`core/storage`). Only the owner shares, unshares or deletes; a share counts only while the member is active in the owner's circle; a member who uploads for the owner keeps an automatic share. Case photos are filed in the owner's vault. The seed gives Baba's policy schedule a synthetic PDF, shared with Rahul.
- **Claim appeals (spec §6.13):** `POST /appeals` (`{"letter_text": ..., "acting_for_user_id": ...}`) reads a settlement letter (the sample is `data/samples/settlement_letter_baba.txt`), checks every extracted value against the letter text, pulls the policy clause and hospital record through the gateway, matches grounds from `config/rules/appeal_grounds.yaml`, and drafts an appeal. Each number in the draft must cite a case fact (`[F<n>]`); a draft with an uncited or unknown number is rejected and replaced by a deterministic template. `POST /appeals/{id}/approve-send` files it with the insurer (`grievance` mock MCP server) after a fresh approval; later stages hand the user the IRDAI Bima Bharosa or Ombudsman portal, because Saathi never files with a regulator itself. Stage timings are in `config/rules/grievance.yaml`. The LLM sits behind `integrations/llm`: a router with per-task fallback chains, caching and a per-case token budget (`config/llm.yaml`). Without `SAATHI_OPENAI_API_KEY` every task uses the deterministic mock.
- **Money owed (spec §6.14):** the daily job reads Paytm order history through the gateway and tracks failed debits against RBI turnaround times in `config/rules/rbi_tat.yaml` (deadline and ₹ per day of compensation). Rows close on their own when Paytm or the bank statement shows the reversal. `GET /money-owed` lists them with deadline and compensation due; `POST /money-owed/{id}/raise` raises a dispute once the deadline has passed. The same job raises reminder alerts for TAT deadlines, overdue refunds, appeals waiting for review and appeals due for escalation.
- **Privacy and security (spec §11):**
  - **Consents and your data:** each consent template states its purpose and the playbooks it serves (`used_by`), and the gateway only fetches bank data under a consent given for the calling purpose.
  - **Export and delete:** `GET /me/export` downloads everything Saathi holds about the user. `POST /me/delete/code` and then `DELETE /me` (with that fresh code) delete the account: consents are revoked and their data deleted, along with the user's vault files and cases, and an audit entry is kept.
  - **Access control:** every route except health, sign-in, AA webhooks and the consent template list needs a signed-in user; a test sweeps every route to check this.
  - **Rate limits:** OTP requests per phone and per IP, API calls per user, and voice calls per user (`config/rules/rate_limits.yaml`).
  - **Headers and request IDs:** responses carry security headers (HSTS in production), `Cache-Control: no-store` and an `X-Request-ID`.
- **LLM safety (spec §11-12):**
  - **Before any provider sees text:** `integrations/llm/guard.py` replaces names, phones, emails, UPI handles, Aadhaar, PAN and account numbers with tokens, and puts the values back afterwards. Instruction-like text inside letters is blanked out without moving any characters.
  - **Reading letters:** the provider only quotes from the letter; Saathi finds the positions itself and checks every value against the letter text.
  - **Routing:** `integrations/llm/router.py` gives each task a fallback chain (`config/llm.yaml`), caches identical extraction calls and enforces a token budget per case. An unreadable letter goes to a specialist.
- **Golden evals (spec §12):** `tests/golden/` covers Rahul's own SOS (an honest "no admission found"), the Family SOS, the EMI alert, bill shock, the appeal letter, the failed UPI payment and the Scam SOS. They assert exact figures, that every ₹ amount shown traces to a case fact with its source, and that English text contains no other script.
- **Observability:** JSON logs, one line per request with the request ID and trace ID; phones, emails, account numbers and tokens are redacted before a line is written. OpenTelemetry traces (FastAPI, SQLAlchemy and a `gateway.invoke` span per tool call, carrying the tool name and decision but no arguments) export only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set. Sentry runs only with `SENTRY_DSN` and drops request bodies, headers, users and personal data before sending.
- **Production image:** `services/saathi_api/Dockerfile` is a multi-stage build that runs as a non-root user, has a health check and trusts proxy headers only from `FORWARDED_ALLOW_IPS`; `MIGRATE_ON_START=true` runs Alembic first. It defaults to `SAATHI_ENV=production`, which removes `/dev` and the docs and requires real keys from the environment. Deploy it in an Indian region behind TLS.
- **Demo:** `docs/DEMO_SCRIPT.md` is the six-minute §13 walkthrough. `make demo` plays it offline in-process (network blocked) and checks every figure.

The mock AA keeps its consents in memory, so run the 2.0 API as a single process. For a hands-free demo set `MOCK_AA_AUTO_APPROVE_SECONDS=2`. To use Setu, set `AA_PROVIDER=setu` and the `SETU_*` values, and register `<public url>/aa/webhooks?token=<SETU_WEBHOOK_TOKEN>` as the notification URL on the Bridge.

Run it with `make api` (http://localhost:8200, docs at `/docs` outside production), or on Windows: `$env:PYTHONPATH=".;services"; .venv\Scripts\python -m alembic upgrade head; .venv\Scripts\python -m uvicorn saathi_api.main:app --app-dir services --port 8200`. Tests: `make test-py` (ruff, mypy --strict, pytest).

### Saathi 2.0 website (React)

`apps/website` is the 2.0 website on the 2.0 API.

- **Public site:** landing and privacy pages.
- **Web app:** every journey the mobile app covers, in English, Hindi and Marathi, on a responsive layout (sidebar on desktop, bottom bar with an SOS button on phones):
  - Home and readiness;
  - Money SOS with a live plan and approval;
  - alerts with evidence;
  - cases with a live timeline;
  - Family Circle;
  - the consent dashboard;
  - Recover;
  - the vault;
  - cashless hospitals;
  - Scam SOS;
  - settings with data export and account deletion.
- **Voice (M15):** the microphone in Saathi chat and Money SOS, and a **Listen** button on every Saathi reply (played from an object URL, so the CSP allows `media-src blob:`). Before the first voice use a dialog explains that the recording or text goes to Sarvam AI for processing and that Saathi doesn't store the audio; the answer is kept in the browser and sent with each request, and Settings shows and withdraws it.
- **Run it:** `make api`, then `make website` (http://localhost:5180).
- **Sessions:** the website keeps no token in storage. The refresh token is an HttpOnly cookie used only with `X-Saathi-Client: web`.
- **Production:** `apps/website/Dockerfile` serves it from nginx with a strict CSP and proxies `/api` to the API.

Details in `apps/website/README.md`. `apps/web` remains the v1 app.

### FinSaathi mobile app (Flutter)

`apps/mobile` is the 2.0 app, published as **FinSaathi** (`in.finsaathi.app`; Play Store build and listing in
`apps/mobile/store/README.md`), spec §10: onboarding with phone OTP, Home with the readiness score and Money SOS, the SOS flow (voice, text or photo, who it is for, plan with evidence, biometric approval), alerts, the consent dashboard with the Account Aggregator in a WebView, Family Circle, Recover (appeals and money owed), an encrypted offline vault, the live case timeline, settings, English/Hindi/Marathi, and an Android home-screen Money SOS widget. Voice (M15): the microphone sends the app's language as a hint, **Listen** reads Saathi's chat replies and the SOS plan aloud (`audioplayers`, from memory), and a one-time dialog asks before any audio or text goes to Sarvam AI (More shows and withdraws it). `make mobile-get && make mobile-run` runs it against `make api`; `make test-mobile` runs analyze and the widget tests. Details in `apps/mobile/README.md`.

## Repository layout

The repo is moving to the Saathi 2.0 monorepo layout (`docs/SAATHI_2.0_SPEC.md` §2); `docs/V1_AUDIT.md` maps v1 code to the spec. The v1 app lives in `services/api` (Express API) and `apps/web` (React app), playbooks in `playbooks/`, and synthetic sample records in `data/fixtures/`. The 2.0 Python backend lives in `services/saathi_api` (FastAPI app), `core/` (domain logic), `db/` (models and migrations) and `tests/`. The Flutter app is in `apps/mobile`; `apps/console` is still a placeholder.

## Sample accounts

The accounts, statements, transactions, loans, and offers in `data/fixtures/` are sample data, not real customer data.

| Account | Passcode | Profile |
| --- | --- | --- |
| Neha Kulkarni | `2468` | Product analyst in Powai. Her father is in the ICU at City Hospital, Thane; family health floater, ₹38,420 balance with rent due before salary, mutual funds, and a pre-approved personal loan. |
| Arjun Mehta | `1357` | A healthy savings buffer, so savings often beat credit. Admitted at Sunrise Hospital, Bengaluru; his policy covers almost all of the bill. |
| Riya Sharma | `8642` | Tight savings and an EMI due before payday. Has a family health policy but no hospital admission on file. |
| Saathi Support Desk | `9999` | Specialist queue. Read-only Resolution Passports; cannot approve actions. |

The sign-in card has a **Use sample passcode** helper.

### Neha's story (Money SOS)

1. Sign in as Neha and tap **Money SOS** (header on desktop, floating button on phones). The SOS screen ("Saathi, madad karo") takes one story by voice or text, in any language, and offers **Ask a specialist to call me**.
2. Tap **Hospital deposit** or say "Papa ICU mein hai, ₹80,000 deposit maang rahe hain. Kya karun?" Saathi asks once for permission, then fetches her records through the MCP partner servers: the policy from the insurer (`insurer.get_policy`, `insurer.check_coverage`), the admission and bill from the hospital (`hospital.get_bill`), and her balance, bills due before salary, and mutual funds through Account Aggregator (`aa.fetch_fi_data`).
3. The answer: "Cashless covers ₹55,000. You can pay ₹10,000 now. The real gap is ₹15,000." The ₹10,000 is her ₹38,420 balance minus ₹22,000 rent and a ₹6,420 card bill due before salary. The room-rent cap (policy clause 3.2) and the missing discharge summary are flagged with their sources.
4. The options are ranked on cost, risk, time, and effort only: claim plus a 3-month ₹15,000 plan (recommended, ₹65,000 less borrowed than a full loan), claim plus savings (breaks her emergency buffer), claim plus redeeming mutual funds (too slow for an urgent deposit), a full ₹80,000 pre-approved loan, and waiting for reimbursement.
5. **Approve plan** shows every step (claim, discharge summary request, ₹10,000 payment link, ₹15,000 plan) for explicit approval; the simulated partners then complete them on the case timeline.

Anything the records cannot answer is asked for, and anything the customer says replaces the records. If they decline access, Saathi asks for the details instead. The insurer, hospital, lender, and Account Aggregator responses are simulated.

## The app

- **Money SOS**: one button for any money emergency (header, Home, and a floating button on phones). It opens a voice-first chat with emergency shortcuts and a specialist call-back.
- **Home**: greeting, the four entry points (Ask Saathi, Check Financial Health, View Goals, Explore Insights), proactive "For you" insights, this month at a glance, goals, and recent chats.
- **Saathi**: a multi-turn chat. Every message, including suggestion chips, goes to `POST /api/chat` exactly as typed. Conversations are saved with an automatic title (for example "Hospital Bill Assistance" or "Unknown UPI Transaction"), and can be reopened, renamed, or deleted from the history sidebar (a drawer on phones). The composer supports text, attachments (bill or insurance policy), and voice (record, review the transcript, then send; Sarvam speech-to-text when enabled, otherwise the browser's speech recognition).
- **Insights**: KPI cards (income, spending, savings, upcoming obligations, outstanding debt, financial health) and charts with tooltips and legends (income vs expenses, spending by category, cash flow, debt/EMI, savings progress, upcoming obligations), plus these tabs:
  - **Assets & net worth**: link your PAN once (the KYC PAN or one you type, with explicit consent) and Saathi pulls every holding linked to it, IndMoney-style: stocks from the CDSL/NSDL demat statement, mutual funds from the CAMS/KFintech statement, bank balances and FDs through the Account Aggregator, and PPF/EPF. It shows net worth, allocation, the 6-month trend, gains, liquid money, and holding-level tables, and Saathi can answer "How is my money invested?" from it. Read-only, and you can unlink at any time.
  - **Cash flow forecast**: a Power BI-style report with KPI tiles, what-if slicers (salary delay, which bills to include), a combo chart (daily money in and out as bars, the running balance as a line, payday and the lowest point marked, hover tooltips), and the biggest payments before payday.
  - **Credit health** and **Can I afford it?**
- **Goals**: add, edit, pause, complete, or delete goals; each shows the remaining amount, the monthly amount needed, progress, and expected completion. Saathi takes active goals into account (for example, an iPhone purchase is checked against a car goal).
- **More**: profile, financial profile, linked accounts, chat history, uploaded documents, financial cases, notifications, consent management, privacy, connected services, data permissions, language, theme, notification preferences, help, FAQs, and about.
- Light and dark themes (header toggle, saved in the browser), responsive down to phone widths.
- **App / Web** switch in the header. On a computer, App shows the mobile app inside a phone frame and Web shows the full desktop layout; on a phone, App is the native mobile layout and Web requests the desktop layout. The choice is saved, and switching keeps you signed in on the same screen.

### How a conversation works

1. `assistant/nlu.ts` reads the message (English, Hindi, or Hinglish): the intent, amounts and what they refer to (bill, insurance cover, what you can pay), dates, and items.
2. `assistant/turn.ts` keeps a structured context per conversation (`context.slots`, each value with its source). For a hospital bill it first asks to check the policy, the hospital's bill, and the bank balance through the MCP partner servers (`assistant/records.ts`), then asks only for what is still missing, for example: "I found your Family health floater with Insurer partner (simulated), with a sum insured of ₹5,00,000… tell me the amount the hospital's insurance (TPA) desk pre-authorised."
3. Once the inputs are known, deterministic TypeScript does the maths: funding gap = max(bill − insurance − what you can pay, 0). Saathi asks for consent inline before reading account records, then the agent graph gathers evidence and the decision service ranks options on cost, risk, time, and effort only. Partner commission is never considered.
4. Replies carry cards (funding gap, recommended plan, transactions, affordability, goal drafts) and quick replies. "Why this plan?" shows the information used and its source, the calculation, alternatives, and risks. Low-confidence values are flagged for confirmation.
5. Actions (dispute, secure account, claim, loan application, specialist handoff) are prepared, shown in full, and run only after explicit approval.
6. **Applying for a loan or buying a policy** is only possible when Saathi's recommended option includes one (for example the ₹15,000 exact-gap loan in Neha's hospital plan, or term cover for a family with a protection gap). The plan card then shows the product with its EMI, rate, and total cost, and "Apply for loan" / "Buy policy" walks through a review, the Key Fact Statement (APR including fees, total repayable, cooling-off) or the proposal (free-look period), and a final consent before anything is sent. Asking Saathi directly for a loan or a policy does not open a sale; it asks what the money or cover is for. `GET /api/cases/:id/product` returns 404 when nothing is being suggested.

Unknown values stay unknown: Saathi never substitutes a preset bill, cover, or contribution.

## Architecture

```
apps/web/src/
  pages/           Landing, Home, Saathi (chat), Insights, Goals, More
  components/      chat/ (Composer, HistoryPanel, MessageCard), CasePanel (plan drawer), WhyPlan, charts, ui primitives
  api.ts           Typed API client; user-facing errors never expose technical details
  router.ts        Hash routes: #/, #/saathi[/:id], #/insights, #/goals, #/more[/:section]
  theme.ts         Light/dark theme persisted in localStorage
  voice.ts         Voice input state machine (idle, listening, processing, ready, error)
services/api/src/
  routes/          REST API (auth, chat/conversations, cases, evidence, actions, goals, insights, partner callback)
  assistant/       nlu.ts (understanding), turn.ts (slot filling, follow-ups, titles, cards, quick replies),
                   language.ts (script detection and translation in and out of 11 languages)
  holdings.ts      Portfolio and net worth from the holdings linked to a PAN (aa.fetch_holdings MCP tool)
  products.ts      The loan or policy inside Saathi's recommended option, with its full costs
  agent/graph.ts   LangGraph.js StateGraph: classifier -> consent gate -> context retriever -> policy RAG
                   -> bill / transaction / EMI auditor -> decision service -> explainer (| human review)
  hospitalDecision.ts, decision.ts
                   Deterministic exact gap, EMI, affordability, guardrails, option scoring (no LLM maths)
  goals.ts, insights.ts, financialContext.ts
                   Goals store and maths, KPI and chart data from statements, the per-user financial context
  actions.ts       Prepare -> approve (payload-hash bound) -> gated partner writes
  mcp/             Tool allowlist + gateway (strict schemas, case scope, consent, approval-bound writes, audit)
  partners.ts      n8n webhook + signed callbacks, or a local simulated partner with the same contract
  integrations.ts  OpenAI (redacted, consent-gated) and Sarvam adapters
  mcpServers.ts    Standalone host for the simulated partner MCP servers (npm run mcp)
playbooks/         YAML playbooks
data/fixtures/     Sample data: bill/policy documents, profiles, statements, UPI transactions, loans, offers, users
```

### MCP: partner servers, gateway as MCP client

Each partner contract is an MCP server built with the official SDK: `insurer.v1`, `provider.v1` (hospital/TPA), `payments.v1`, `lender.v1`, `aa.v1` (Account Aggregator), `crm.v1` (Paytm Support), and `knowledge.v1`. The Saathi gateway runs its checks (allowlist, schema, case scope, playbook scope, consent, approval token, payload hash) and then calls the partner through an MCP client; partners only receive the tool arguments and the customer id in `_meta`. By default each simulated partner runs in-process; set `MCP_URL_<SERVER>` (for example `MCP_URL_INSURER=http://127.0.0.1:8000/mcp/insurer`) to reach a Streamable HTTP server instead. `GET /api/mcp/servers` shows each server's transport.

The same servers are exposed at `http://127.0.0.1:8000/mcp/<server>` (stateless Streamable HTTP, bearer token from `MCP_PARTNER_TOKEN`, or the local token printed at startup).

### Playbooks

Every journey is a playbook in `playbooks/*.yaml`: its triggers (English, Hinglish, Devanagari), urgency, auditor, rules engine, the MCP tools it may read and write, and its exit condition. **The gateway denies any tool the active playbook does not declare.** Hospital, UPI fraud, and EMI use unit-tested rule modules; failed UPI refund is fully declarative, evaluated by a small safe expression language (no eval).

### Trust rules enforced in code

- The client never supplies `customer_id`. Every read checks ownership, and other customers get a 404.
- Reads through the gateway need consent. Writes also need a short-lived approval token bound to the case, action, person, and payload hash. A changed amount is rejected.
- Uploaded documents pass a confidence gate. Automated claim and credit steps pause and a specialist is recommended when confidence is low.
- The audit log stores tool names, scopes, decisions, and references, never document contents or keys.

### n8n (optional)

Set `N8N_WEBHOOK_URL` and `N8N_WEBHOOK_SECRET`. Saathi POSTs `saathi.action.approved` with headers `x-saathi-signature: sha256=<HMAC of body>` and `idempotency-key`. Your workflow calls back `POST /api/partners/callback` with:

```json
{ "event_id": "unique-id", "case_id": "SA-XXXXXXXX", "action_id": "ACT-XXXXXXXX",
  "tool": "claim.submit", "status": "acknowledged | completed | failed", "message": "..." }
```

The callback must be signed the same way. Duplicate `event_id`s are ignored. If n8n is unreachable, Saathi records the fallback in the timeline and uses the local simulated partner.

### Voice, languages, and AI

Customers can chat in English, Hinglish, Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, or Odia. Saathi detects the script of each message (`assistant/language.ts`), translates it to English for the pipeline (Sarvam first, OpenAI as a fallback), shows "Saathi understood: …" under the message, and replies in the same language, with a "Show in English" toggle. The globe picker in the composer can force a reply language, even for English input. Translations that change any amount are discarded. Voice input uses Sarvam speech-to-text (with automatic language detection) after a voice consent, or the browser's speech recognition otherwise.

When the rule-based parser can't tell what a message is about (for example "Diwali is coming and the family wants that 1.2 lakh fridge and TV combo, will it hurt?"), OpenAI classifies it into one of Saathi's journeys with the amount and item (`interpretMessage` in `integrations.ts`). Saathi shows "Saathi understood: …" under the message and runs that journey, so the maths still comes from the deterministic services. An amount the customer didn't write is dropped. Common phrasings such as "I need 60000 to buy a car" are understood by the rules directly, without AI.

OpenAI also answers questions the deterministic journeys don't cover (for example "What is the difference between a mutual fund and an FD?") after the customer taps "Allow AI answers" once in chat. It receives redacted text and only the figures Saathi already has, and a numeric guard discards any answer containing rupee amounts that weren't in those figures. Without OpenAI, every reply comes from the deterministic pipeline. **More > Connected services** shows which providers are connected.

The Paytm Saathi logo is the same in Web and App views. The only exception is the Saathi tab in the app's bottom navigation, which is a raised "Saathi AI" orb (`AssistantMark`).

## Deploy FinSaathi 2.0 (Render + Vercel)

The 2.0 API (`services/saathi_api/Dockerfile`) runs on Render with a free PostgreSQL database (`render.yaml`
Blueprint), and the 2.0 website (`apps/website`, Root Directory on Vercel) is served by Vercel, which proxies `/api` to
Render (`apps/website/vercel.json`). The demo runs the API with `SAATHI_ENV=dev`. Step-by-step setup, the environment
variables to fill in, post-deploy checks and limitations: [`docs/DEPLOY.md`](docs/DEPLOY.md).

## Deploy to Vercel (v1)

The repo deploys as one Vercel project: the React app is served from Vercel's CDN, and the Express API runs as a single Node.js function behind `/api/*` and `/mcp/*`.

- `vercel.json` runs `npm ci`, then `npm run vercel-build`.
- `scripts/vercel-build.mjs` builds the frontend and bundles `services/api/src/vercel.ts` with esbuild. It writes `.vercel/output` using Vercel's [Build Output API](https://vercel.com/docs/build-output-api/v3): static files, the `api` function with `data/fixtures/` and `playbooks/` beside it, and the routes and security headers.
- `.vercelignore` keeps `.env`, saved SQLite files and the pitch PDFs out of uploads.

**Steps**

1. Push the repo to GitHub, then in Vercel choose **Add New > Project** and import it. Keep the root directory as the repo root; `vercel.json` sets the build. Or, from the repo root, run `npx vercel` for a preview and `npx vercel --prod` for production.
2. In **Project > Settings > Environment Variables**, add:

| Variable | Value |
| --- | --- |
| `JWT_SECRET_KEY` | At least 32 random characters. **Required**: without it each function instance signs its own sessions and users get signed out. |
| `OPENAI_API_KEY`, `OPENAI_ENABLED=true`, `OPENAI_MODEL` | Optional, for AI understanding, answers and photo OCR |
| `SARVAM_API_KEY`, `SARVAM_ENABLED=true`, `SARVAM_TRANSLATE_MODEL` | Optional, for Indian-language chat and voice |
| `DEMO_DATE` | Optional; defaults to `2026-10-03` |
| `N8N_WEBHOOK_URL`, `N8N_WEBHOOK_SECRET` | Optional; otherwise the built-in simulated partner is used |

3. Redeploy after changing variables.

On Vercel the API automatically trusts Vercel's proxy (for rate limits), uses the deployment URL as `PUBLIC_API_BASE_URL`, and stores saved state in `/tmp/saathi.sqlite3`. Simulated partner updates arrive 1.5 seconds apart and finish in the background through Vercel's `waitUntil`.

**Limits of this setup:** `/tmp` is per function instance and temporary. Conversations, goals and linked PANs survive while an instance stays warm, but are lost on a cold start or when traffic is spread over several instances. Sample accounts and data always come back because they ship with the function. That is fine for a demo; for lasting data, point `services/api/src/db.ts` at a hosted database (for example Turso or Postgres). The live status stream reconnects every 60 seconds because of the function time limit, which the browser handles automatically.

## Local secrets

Keep keys in the ignored `.env` file only. Never commit credentials or paste them into chat. Rotate any API key that has been shared outside its provider dashboard. To enable an integration, set its `*_API_KEY` and the matching `*_ENABLED=true`, then restart `npm run dev`. The API prints `OpenAI: ready | Sarvam: ready` at startup when both are picked up from `.env`, and `GET /api/integrations/status` reports the same. The automated test suite switches both off so it never calls live providers; the browser end-to-end run uses them. OpenAI receives redacted text only after a per-request consent, and Sarvam receives audio only after a transcription consent. Provider calls are not tested against live accounts by the automated suite.

## Prototype limits

This build uses sample data, not production systems. Insurer, lender, and payment outcomes are simulated, and offers are labelled sample offers (no Mochatrade or lender API is connected). Holdings fetched by PAN are simulated sample statements; no CDSL, NSDL, CAMS, KFintech, or Account Aggregator connection is made. Policy retrieval is a local keyword index (Cognee is not connected). There is no OCR for scanned PDFs (upload photos of the pages instead, with OpenAI enabled), no encrypted document storage, no tamper-evident ledger, and no production-grade PII detection. Sample passcodes are not secrets. Do not upload real customer or financial documents. Security and consent are prototype design, not a compliance certification.

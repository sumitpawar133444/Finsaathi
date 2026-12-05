# FinSaathi Voice — Prototype Build and Deployment Plan
**Build with Google Gemini Hackathon · Team Sumetric · Prototype phase (deadline 6 December 2026, 11:59 PM IST)**

Put this file in the repo at `docs/GEMINI_PROTOTYPE_PLAN.md`. Work through the milestones in order (Section 4). Each milestone has a Cursor prompt and a "done when" checklist. Keep `docs/SAATHI_2.0_SPEC.md` and `AGENTS.md` in place; this plan adds to them.

---

## 1. What the judges asked for, and how we prove each point

| # | Shortlist feedback | What we build | How we prove it in the demo |
|---|---|---|---|
| R1 | Live Account Aggregator instead of mocks | Real AA consent flow and data fetch through a licensed AA's sandbox (test bank accounts) | Show the AA consent screen, the webhook arriving, and real sandbox statements flowing into the plan |
| R2 | Live insurer/hospital APIs instead of mocks | Cashless eligibility and pre-authorisation over the National Health Claims Exchange (NHCX) sandbox, using its FHIR R4 profiles | Show the eligibility request and pre-auth response from the sandbox, with message IDs in the audit log |
| R3 | Low-latency multilingual voice under stress and noise | Gemini Live voice with noise handling, plus a repeatable latency and accuracy test harness | A results table (latency p50/p95, key-detail accuracy by language and noise level) on screen and in the README |
| R4 | Strict biometric and spoken approval before claims or loans | Two-step approval: an exact spoken confirmation, then a device biometric that signs the exact action | Show a mismatched amount being rejected, then a correct approval, signature verified, and the action executing |
| R5 | Gemini Enterprise depth (25% of score) | ADK agents on Vertex AI Agent Engine, registered in a Gemini Enterprise app for hospital and insurer staff | Show staff using FinSaathi inside the Gemini Enterprise web app |

**Honesty rule for the demo:** say exactly what is live and what is sandbox. "Live sandbox APIs with test accounts" is true and strong. Production access needs regulated partners (an AA data user for bank data; insurer and hospital onboarding for NHCX), and we say so.

---

## 2. Rules for the AI coding agent (add to `AGENTS.md`)

1. **Gemini for voice and reasoning.** Use the Gemini Live API for real-time voice and Gemini models on Vertex AI for reasoning and tool calling. Remove other speech and LLM providers from the hackathon build (keep them behind the existing interfaces, switched off).
2. **No LLM money maths.** Amounts come only from the deterministic decision engine. The agent may read numbers out; it may never produce them.
3. **Write actions are gated.** Filing a claim, accepting a loan, sending a payment link or pre-auth request needs a valid approval token (Section 5). No token, no call, no exceptions; add tests that try to bypass it.
4. **Real sandboxes, no hand-made mocks** for AA and NHCX. Keep mocks only as an offline fallback behind a flag (`INTEGRATIONS_MODE=sandbox|offline`), off by default.
5. **Don't invent endpoints.** Follow the provider's official docs for AA, NHCX and Gemini. Mark anything unverified `TODO(verify)` and list them at the end of each task.
6. **Measure, don't claim.** Latency and accuracy numbers shown in the demo come from the test harness output, not from estimates.
7. **Secrets in Secret Manager**, never in the repo. Synthetic people and test accounts only.

---

## 3. Target architecture

```
Flutter app / React web / Gemini Enterprise (staff)
        │  audio (WebSocket)               │ text (Gemini Enterprise app)
        ▼                                  ▼
voice-gateway (Cloud Run, WebSocket)    ADK agent on Vertex AI Agent Engine
  • noise handling, VAD, barge-in          (registered in Gemini Enterprise)
  • Gemini Live API session                       │
  • ADK live runner ── tools ─────────────┬───────┘
                                          ▼
core-api (Cloud Run, FastAPI)
  • decision engine (deterministic)   • consent service
  • approval service (Section 5)      • case + timeline + audit ledger
  • integrations: AA sandbox client, NHCX client, UPI payment link (sandbox)
        │
Cloud SQL (PostgreSQL) · Cloud Storage · Pub/Sub · Secret Manager · Cloud Logging/Trace
```

**ADK agent design:** one orchestrator agent with sub-agents — `intake` (language, intent, missing details), `evidence` (calls AA, policy and NHCX eligibility tools), `planner` (calls the decision engine, ranks options), `action` (prepares write actions and requests approval), `guardrail` (blocks fund/stock advice and any number not returned by a tool). The same agent code runs in two places: the ADK live runner inside `voice-gateway` for voice, and Vertex AI Agent Engine for the Gemini Enterprise text channel.

---

## 4. Milestones with Cursor prompts

Dates assume work starts 27 November. Each milestone ends with tests passing and a short entry in `CHANGELOG.md`.

### G0 — Project setup (27 Nov)
> Read `docs/GEMINI_PROTOTYPE_PLAN.md`. Create a `gemini/` workspace in the repo: `voice-gateway/` (Python, FastAPI WebSocket), `agents/` (ADK agents), `integrations/aa/`, `integrations/nhcx/`, `approvals/`. Add `INTEGRATIONS_MODE` and `GOOGLE_CLOUD_PROJECT`/`REGION` settings, Dockerfiles for each service, and a `make dev` that runs everything locally against sandboxes. Don't change existing features.

Done when: services start locally; health endpoints return OK; no secrets in the repo.

### G1 — Gemini Live voice (28–29 Nov)
> Implement `voice-gateway`: a WebSocket endpoint that streams 16 kHz mono PCM from the client to a Gemini Live API session and streams audio back. Use the ADK live/bidi streaming runner so the orchestrator agent and its tools run inside the session. Support barge-in (user interrupts the agent), automatic voice activity detection with configurable sensitivity, and English, Hindi, Marathi and Hinglish. Add a system instruction that makes the agent read back every amount, relation and hospital name, and ask to repeat when unsure. Log per-turn timings (end of user speech → first audio byte back). Follow the official Gemini Live API and ADK streaming docs; mark unverified parameters `TODO(verify)`.

> In Flutter and React, replace the old voice input with a client for this WebSocket: capture with echo cancellation, noise suppression and automatic gain control turned on, show a live transcript, and allow push-to-talk as a fallback in very noisy places.

Done when: a Hinglish SOS conversation runs end to end by voice; interrupting the agent works; per-turn timings appear in logs.

### G2 — Live Account Aggregator (30 Nov)
> Implement `integrations/aa` against Setu's sandbox using its official docs: create consent (purpose, FI types, date range, expiry), redirect/WebView to the AA consent screen, verify the consent webhook, request and fetch FI data, decrypt if required, and normalise into the existing accounts/transactions tables. Store raw data encrypted with deletion at consent expiry. Wire it to the `evidence` agent's tool. Keep `offline` mode as a fallback only.

Done when: a test user approves consent on the AA sandbox screen and real sandbox transactions drive the "pay now" figure.

### G3 — NHCX: eligibility and pre-authorisation (1 Dec)
> Implement `integrations/nhcx` for the provider side, following the NHCX/ABDM sandbox documentation and the NRCES FHIR R4 profiles for health claims: participant authentication, fetching the receiver's public key, JWE-encrypting FHIR bundles, `CoverageEligibilityRequest` → response, and `Claim` (pre-authorisation) → `ClaimResponse`, plus the asynchronous callback endpoint. Map responses into the case (covered amount, conditions, status). Write every message ID and status to the audit ledger. Mark unverified fields `TODO(verify)`.

Done when: a pre-auth request round-trips through the sandbox and its approved amount feeds the decision engine.

**Fallback if sandbox access hasn't arrived by 1 Dec:** run the open-source HCX reference platform or a FHIR R4 server locally, using the same NRCES profiles and the same client code, and label it "standards-compliant claim exchange (sandbox access pending)" in the demo. Switch to the real sandbox the moment credentials arrive.

### G4 — Strict approvals (2 Dec)
> Implement `approvals/` exactly as Section 5: canonical action intents and hashes, deterministic spoken-confirmation matching, device key registration, biometric-signed approvals (Android BiometricPrompt with strong biometrics and a Keystore key; iOS Face ID/Touch ID with a Secure Enclave key; WebAuthn passkeys on web), single-use short-lived approval tokens, and gateway enforcement on every write tool. Add tests: wrong amount spoken, replayed token, expired token, token for a different action, family member approving a parent's money, and a write tool called without a token — all must be rejected.

Done when: every rejection test passes and a correct approval executes the action once (idempotency key).

### G5 — Voice under stress and noise: test harness (3 Dec)
> Build `voice-gateway/tests/voice_bench/`: a script that plays recorded utterances through the same WebSocket path, mixed with background noise at several levels, and records (a) end of speech → first audio byte, (b) whether the key details were captured correctly (amount, relation, hospital, intent), (c) whether the read-back was correct. Output a Markdown and CSV report grouped by language and noise level, with p50 and p95 latency. Include a "stressed speaker" set (fast, emotional, interrupted speech).

Test set to record: 20 utterances each in English, Hindi, Marathi and Hinglish (80 total) from at least 4 different speakers, plus 3 noise beds (hospital corridor, traffic, crowded room) at 3 levels. Use only volunteers who agree, and synthetic details.

Done when: the report is generated from real runs and committed as `docs/VOICE_BENCH.md`.

### G6 — Gemini Enterprise (4 Dec)
> Package the ADK orchestrator for Vertex AI Agent Engine and deploy it. Add an OAuth authorisation resource and register the agent in our Gemini Enterprise app as a custom agent so staff can use FinSaathi in the Gemini Enterprise web app (frontline mode: hospital billing desk and insurer helpline). In this channel the agent can prepare plans and pre-auth drafts; any write action still requires the family's approval on their own device. Follow the official "register and manage ADK agents hosted on Agent Engine" docs.

Done when: a staff user opens FinSaathi in Gemini Enterprise, asks about a case, and gets a cited answer and a prepared pre-auth draft.

### G7 — Hardening and demo data (5 Dec)
> Add rate limits, cost caps per voice session, structured logs with trace IDs, and a "Try the demo" path with synthetic people linked to AA sandbox test accounts. Update the README with architecture, setup, what's live vs sandbox, and the voice bench results.

### G8 — Submission (6 Dec)
Record the 1–2 minute video (Section 7), deploy the final build, submit, and post on LinkedIn tagging Google Cloud, YourStory and Hack2skill with #BuildwithGemini.

---

## 5. Approval protocol (R4)

1. **Prepare.** The `action` agent creates an intent: `{case_id, action (file_claim | accept_loan | send_payment_link | submit_preauth), amount, counterparty, account_or_policy_ref, acting_for, created_at, nonce}`. The server stores it and computes `intent_hash = SHA-256(canonical JSON)`.
2. **Read-back.** The app shows the summary and the agent reads it aloud: "To confirm: file a cashless claim of ₹1,10,000 with [insurer] for Aai's surgery, and set up a ₹30,000 plan. Say 'haan, approve' and the amount."
3. **Spoken confirmation, checked by code.** The user's confirmation transcript is parsed deterministically (not by the model): it must contain an approval phrase in the user's language and the exact amount(s). Mismatch → the agent repeats and asks again. Store the transcript and an audio hash.
4. **Biometric signature.** The app asks for a strong biometric, which unlocks a private key that never leaves the device, and signs `intent_hash + server_challenge`. Web uses a WebAuthn passkey. The server verifies the signature against the device's registered public key.
5. **Approval token.** The server issues a single-use token bound to `intent_hash`, valid for 120 seconds.
6. **Execute.** The tool gateway accepts the write call only with a valid token whose `intent_hash` matches the request. The call carries an idempotency key. The audit ledger records intent, transcript hash, signature, device ID, token ID and result.
7. **Extra rules.** Loans: the Key Fact Statement must be shown and acknowledged before step 3. Someone acting for a parent can approve claims within their granted scope, but money from the parent's account needs the parent's own approval on their device. Voice is never enough on its own for any money movement.

---

## 6. Integration notes and access to request today

| Integration | What to request | Notes |
|---|---|---|
| Account Aggregator sandbox | Developer/sandbox access from one licensed AA or technology provider (for example Setu, or another AA's sandbox) | Sandbox uses test banks and test accounts. Production needs a regulated data user (an "FIU"). |
| NHCX sandbox | Registration through the ABDM sandbox portal; NHCX roles are added to your sandbox credentials after verification | Provider-side flows need a facility identity; ask the sandbox team what test identity a hackathon team can use. Start the fallback in G3 in parallel. |
| UPI payment links | A payment gateway's test mode | Test mode only; no real money in the demo. |
| Gemini Enterprise | A Gemini Enterprise app in your Google Cloud project (trial or edition available to you) | Needed for G6. Check this on day 1, as it can take time to activate. |

---

## 7. Demo video plan (1–2 minutes)

| Time | What's on screen | What you say |
|---|---|---|
| 0:00–0:10 | Title, then a noisy hospital corridor sound | "2 AM. Aai's surgery. ₹1.6 lakh estimate. The policy is Baba's." |
| 0:10–0:40 | Live Hinglish voice SOS in noise; the agent interrupts politely, asks one question, reads back details | Show the latency badge from the live session |
| 0:40–1:05 | AA consent screen (sandbox), NHCX eligibility and pre-auth response | "Live sandbox APIs, not mocks." |
| 1:05–1:25 | Plan ledger with sources; wrong amount spoken → rejected; correct phrase + fingerprint → approved | "Nothing moves without your voice and your fingerprint." |
| 1:25–1:45 | Gemini Enterprise: hospital staff view of the same case | "One agent, for families and frontline staff." |
| 1:45–2:00 | Voice bench table and the end card | "Every number sourced. Every action approved." |

---

## 8. Deployment plan (Google Cloud)

### 8.1 One-time setup
1. **Project and credits.** Create a project for the hackathon and attach the $100 credits. Create a budget with alerts at 50%, 80% and 100%.
2. **Enable APIs.** Vertex AI, Cloud Run, Cloud Build, Artifact Registry, Cloud SQL Admin, Secret Manager, Pub/Sub, Cloud Storage, Cloud Logging, Cloud Trace, and the Discovery Engine API (used by Gemini Enterprise).
3. **Region.** Run Cloud Run, Cloud SQL and Storage in `asia-south1` (Mumbai) to stay close to users and keep data in India. For Gemini models and the Live API, use a location where the models you need are available, and measure latency from India in G5 before choosing.
4. **Service accounts.** One per service, least privilege: voice-gateway (Vertex AI user, Secret accessor), core-api (Cloud SQL client, Storage, Pub/Sub, Secret accessor), agent (Vertex AI user).
5. **Secrets.** AA, NHCX and payment-gateway credentials, signing keys and database passwords go in Secret Manager, mounted as environment variables.

### 8.2 Services
| Service | Where | Key settings |
|---|---|---|
| `voice-gateway` | Cloud Run | WebSocket support, session affinity, request timeout up to 60 min, minimum 1 instance during demo week (avoid cold starts), concurrency tuned to sessions |
| `core-api` | Cloud Run | Minimum 0–1 instances, connects to Cloud SQL through the Cloud SQL connector |
| ADK agent | Vertex AI Agent Engine | Registered in Gemini Enterprise (G6) |
| Database | Cloud SQL for PostgreSQL | Smallest instance for the prototype; automatic backups on |
| Files | Cloud Storage | Private bucket, uniform access, lifecycle rule to delete demo uploads after 7 days |
| Events | Pub/Sub | Case updates and integration callbacks |
| Web app | Firebase Hosting | Rewrites `/api/**` to `core-api` and `/ws/**` to `voice-gateway`, one domain, automatic HTTPS |
| Android app | Firebase App Distribution or GitHub Releases | Share a test build link and QR code with judges |

### 8.3 Pipeline
- Push to `main` → Cloud Build (or GitHub Actions with Workload Identity Federation) builds containers → Artifact Registry → deploys `core-api` and `voice-gateway` to Cloud Run → deploys the web app to Firebase Hosting.
- Agent deploys to Agent Engine are run manually after tests pass (they change what Gemini Enterprise users see).
- Keep a `staging` and a `demo` Cloud Run revision; switch traffic to `demo` only after the full test pass.

### 8.4 Before the deadline
- [ ] Incognito test on a phone: voice SOS in Hinglish, AA consent, pre-auth, approval, timeline.
- [ ] Voice bench report committed and linked in the README.
- [ ] Uptime check on `/health` for both services; error alerts to your email.
- [ ] Budget still under 80%; per-session cost cap working.
- [ ] README states clearly what is live, what is sandbox and what needs regulated partners.
- [ ] Demo video (1–2 min) uploaded; repository link and deployed link in the submission.

---

## 9. Risks and fallbacks

| Risk | Fallback |
|---|---|
| NHCX sandbox access arrives late | Standards-compliant FHIR exchange (G3 fallback), clearly labelled, then switch when access arrives |
| Live API latency higher than hoped from India | Show measured numbers honestly; tune VAD, keep turns short, speak a quick acknowledgement while tools run |
| Gemini Enterprise activation delayed | Deploy to Agent Engine first and demo via the Agent Engine playground, registering in Gemini Enterprise as soon as it's active |
| Credits run low | Minimum instances only on voice-gateway during demo days; stop Cloud SQL outside test sessions; cap session length |

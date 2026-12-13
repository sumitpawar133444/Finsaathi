# Changelog

## ABDM sandbox access

- **Credentials:** the ABDM sandbox client is configured through `ABDM_CLIENT_ID` and `ABDM_CLIENT_SECRET` (local
  `.env`; GitHub: repository variable and secret). Checked live on 13 Dec 2026: the session token comes from
  `https://dev.abdm.gov.in/api/hiecm/gateway/v3/sessions`, the current path in ABDM's NHCX docs. The legacy
  `/gateway/v0.5` base in the approval mail is not used.
- **Registry certificates:** the sandbox registry answers `{"encryption_cert": <PEM>, ...}` with CRLF line breaks, which
  the parser could not read. Fixed, with a test.
- **Sandbox payer:** the default `NHCX_PAYER_CODE` is now `1518@hcx`. The registry returns its certificate and refuses
  `1000003538@hcx` (303001), the other code the docs gave.
- **Check:** `scripts/nhcx_sandbox_check.py` now goes as far as the credentials allow (token, then the payer's
  certificate) and names what NHCX participant registration still has to provide. CI can run it with the repository's
  ABDM secret, on manual runs only: the ABDM gateway answers 403 to GitHub-hosted runners, while the same secret
  works from India.

## Fixes found while recording the demo

- **Voice reply latency (website):** "Reply started N s after you stopped" is now timed on the device, from the end
  of the user's speech (a level above the background-noise floor) to the first reply audio. The gateway's turn timing
  is used only when the device could not time the turn. It used to show "0 s" when the gateway reported no timing.
- **Superseded options (website and app):** after a re-plan, for example when the hospital desk saves the pre-auth
  details, the case page listed the options it replaced again as "Not possible now". The API still returns them,
  flagged `superseded`, as the record; the website and the app no longer show them as choices.
- **Deployment restored:** `render.yaml` (API on Render, now from `main`, with the API's speech provider off) and
  `apps/website/vercel.json` (website on Vercel: the `/api` rewrite to Render, app routes and security headers) are
  back, so pushes to `main` deploy again. The README has a Deploy section in place of `docs/DEPLOY.md`.

## Cleanup: unused code and configuration removed

### Removed
- **Two placeholder services:** `gemini/approvals` and the `gemini/integrations` service (`main.py`, Dockerfile).
  They served only `/health`. Approvals run in saathi-api (`core/approvals`), and the AA webhook and NHCX callbacks
  are saathi-api routes. Also removed from `gemini/dev.py`, compose, `make docker-gemini`, the CI image matrix and
  `.env.example`, together with the settings only they read:
  - `GeminiSettings` Setu, ABDM and NHCX fields, and `missing_aa()` / `missing_nhcx()`;
  - `GOOGLE_CLOUD_REGION`.

  `gemini/integrations/aa/evidence.py`, the agents' bank-balance evidence, stays.
- **Unused Python:**
  - the empty `gemini/integrations/nhcx` package;
  - constants nothing read: `PATTERNS_SOURCE`, `GENERIC`, two `PROFILES_SOURCE`, `subscriptions.STATUSES`,
    `speech.LANGUAGES`;
  - the `grievance.set_status` hook no test or demo called;
  - `TraceContext.child`;
  - voice bench `dbfs`, `silence` and `Style`.
- **Unused configuration:** `config/rules/gateway.yaml` (no reader; approvals are configured in `approvals.yaml`),
  and `COGNEE_API_KEY` and `MOCHA_TRADE_API_KEY` in `.env.example`.
- **Unused website code:** `components/Logo.tsx`, `Stat`, `DsButtonLink`, `PRERENDERED`, the `getGoal` API call,
  and 47 translation keys no screen uses (in English, Hindi and Marathi).
- **Website packages:** dropped the unused `@fontsource-variable/anek-devanagari` package. The two fonts used only
  by `npm run og-image` are now dev dependencies.
- **Mobile:** one test fixture no test read, and its export line.
- **Repository clutter:**
  - IDE settings (`.idea/`) are no longer tracked; `.idea/` and `.vscode/` are now ignored;
  - the duplicate root copy of the Gemini plan (its one newer line, Setu as the AA provider, moved into
    `docs/GEMINI_PROTOTYPE_PLAN.md`);
  - a stale `.vercelignore` entry;
  - a changelog section that appeared twice.
- **Pitch and status material:** `PPT_IDEA/` (slide screenshots) and the v1 build-status report
  (`docs/PAYTM_SAATHI_BUILD_STATUS.html` and `.pdf`).
- **The Render and Vercel demo deployment:** `render.yaml`, `docs/DEPLOY.md` and `apps/website/vercel.json`. The
  Google Cloud deployment (plan §8) replaces them.
- **Placeholders:**
  - the Redis service, its volume and `REDIS_URL` / `REDIS_PORT` (nothing read them);
  - the v1 API's unused `DATABASE_URL` and its wait on Postgres in compose;
  - the empty `apps/console`.
- **The website's read-aloud feature,** which used Sarvam text-to-speech: the Listen button, its consent and Settings
  section, the `speak` call, 14 translation keys and the CSP's `media-src blob:`. Voice on the website is Gemini Live
  only.
  - The API's speech endpoints stay behind their interface, switched off (`SPEECH_PROVIDER=mock`, the default), as
    AGENTS.md asks.
  - The mobile app's Listen button and voice notes are unchanged.

### Changed
- Duplicated helpers now have one home:
  - `saathi_api/deps.get_session` uses `db.session.session_scope`;
  - the evidence `fact()` builder lives in `core/insights/views` (credit no longer has its own copy);
  - `category_label` lives in `core/transactions/service` next to the category labels;
  - routers share `saathi_api/denials.http_denied`.
- `make voice-bench` takes `USER_ID=` (`USER` is always set on macOS and Linux).
- CI builds and smoke-tests the claims-exchange image.
- `pdfminer.six` is declared, since the PDF parser imports it.
- `.env.example` lists the claims-exchange and FHIR-validator ports.

## FinSaathi Voice G7: hardening and demo data

### Added
- **Voice session limits** (`gemini/voice-gateway/voice_gateway/limits.py`, `config/rules/voice_session.yaml`):
  - **Cost meter:** prices each turn's billed tokens at Google's Gemini 3.8 Live rates (Vertex AI pricing page, read
    2 Dec 2026):
    - input: text $0.75, audio $3.00, video $1.00 per 1M tokens;
    - output: text $4.50, audio $12.00 per 1M tokens.
  - **How it counts:** the Live API bills every turn for the whole context window, so the meter adds up the usage
    each turn reports. A turn with no report (an interrupted one) is estimated from the audio the gateway measured,
    at Google's 25 tokens a second, context included.
  - **Caps per session:** $0.40, 15 minutes, 10 minutes of user audio, 60 turns.
    - Near a cap: at 80%, the client gets `session_limit_warning` and the agent is told to wrap up.
    - At a cap: user input stops going to the model, the client gets `session_limit` with the reason, and the socket
      closes with 4408 after the reply in progress (6 s at most).
  - **Admission before a session opens:**
    - connection attempts per address (4429);
    - sessions per user per hour, counted in the new `voice_sessions` table so the limit holds across instances
      (4429);
    - at most 2 open sessions per user on an instance (4429);
    - the day's estimated spend across all users against a $15 budget (1013, "Voice is paused for today").
  - **Session records:** every session is recorded with its trace ID, turns, audio seconds, tokens by kind, cost and
    whether that cost came from usage, an estimate or both.
  - **Other limits:** typed messages in a voice session are rate-limited too.
- **Rate limits** (`config/rules/rate_limits.yaml`): demo starts per address, staff calls per staff member, voice
  connections per address, voice sessions per user, and typed messages per voice session. These are in addition to
  the existing sign-in, API and speech limits. `RATE_LIMITS_ENABLED=false` turns the request-rate limits off for
  local load tools; cost caps and the daily budget always apply.
- **Trace IDs in every log line** (`core/observability/trace_context.py`):
  - **Where the trace comes from:** each API request and voice session takes its trace from the caller's
    `traceparent`, else Cloud Run's `X-Cloud-Trace-Context`, else a new one.
  - **What the logs carry:** JSON logs now carry `severity`, `trace_id` and `span_id`. With `GOOGLE_CLOUD_PROJECT`
    set, they also carry `logging.googleapis.com/trace` and `logging.googleapis.com/spanId`, so Cloud Logging groups
    a request's or session's lines.
  - **Where it travels:** API responses return `traceparent`. The voice gateway's `ready` message has `trace_id` and
    the session's caps. Voice log lines also carry the session ID as `request_id`. The staff agent forwards the
    current OpenTelemetry trace to saathi-api.
- **"Try the demo"** (`services/saathi_api/demo.py`, `/demo`, `config/rules/demo.yaml`; on with `DEMO_MODE=true`):
  - **Endpoints:** `POST /demo/start` gives each visitor their own copy of the Rahul scenario and signs them in as
    Rahul. It answers like OTP verify (the website gets the refresh cookie), plus `demo`. Also `GET /demo`,
    `POST /demo/switch` (act as Baba) and the public `GET /demo/available`.
  - **Isolation:** each family lives on demo numbers in the invalid +91 0 range (`+9109WWWWW` plus the persona's
    suffix), with workspace-tagged consent handles and vault keys, so visitors never see each other's cases. The
    mock hospital, insurer, AA and bureau map demo numbers back to their persona (`core/demo/phones.py`).
  - **Expiry:** families expire after 24 hours and are deleted with their files when the next visitor starts. At
    most 300 live at once.
  - **AA sandbox links:** each synthetic person is linked to an Account Aggregator sandbox test account: Setu
    sandbox, test bank Setu FIP-2 (static OTP 123456).
    - With Setu connected, demo families get no seeded bank data. Linking a bank creates a Setu consent for the
      linked test mobile, with the test bank pre-selected through Setu's documented `fipId` context key
      (`core/demo/sandbox.py`).
    - Without Setu, the family's bank data is the synthetic fixture, labelled "Synthetic bank data (AA sandbox not
      connected)".
  - **Production sign-in:** production refuses OTP sign-in to numbers in the synthetic range.
- **"Try the demo" in the website and the app:**
  - **The button:** shown only when `/demo/available` says it is on (the landing page; the app's Welcome and phone
    screens). Starting the demo is treated like an OTP sign-in.
  - **The demo banner or card:** "Demo family · synthetic people · ends <time>", who you are, an "Act as" button
    for each other person, and a "Bank linking in the demo" panel. The panel names the sandbox test bank and its
    OTP, or says the bank data is synthetic.
  - **Errors and languages:** refusals are shown in the visitor's language. Everything is in English, Hindi and
    Marathi.
  - **Tests:** the website has 14 new tests (249 in total) and the app has 23 (307 in total).
- **Migration `0018`:** `voice_sessions` and `demo_workspaces`.
- **README rewritten for the FinSaathi build:** the pitch, what is live versus sandbox versus simulated, the
  architecture diagram, hardening, the voice bench results, setup and layout. The old README (the v1 guide and the
  2.0 API reference) is now `docs/REFERENCE.md`. The 2 Dec synthetic smoke report is committed as harness output in
  `docs/voice_bench/smoke-2026-12-02/`.
- **Tests:**
  - **Meter (`tests/unit/test_voice_limits.py`):** prices; both usage shapes; per-turn pricing; estimates with
    context; caps and the warning.
  - **Gateway (`tests/unit/test_voice_gateway.py`):** the trace and caps in `ready`; the session record; cost-cap
    close 4408; the wrap-up warning reaching the agent; the listening cap with no turns; concurrency, hourly, daily
    budget and per-address refusals; session logs carrying the trace.
  - **Trace context (`tests/unit/test_observability.py`):** parsing; Cloud Logging fields; API responses continuing
    the caller's trace.
  - **Demo (`tests/integration/test_demo.py`):**
    - off by default;
    - one family per visitor;
    - isolation;
    - the SOS plan on demo numbers;
    - switching person;
    - expiry deleting people and files;
    - the per-address limit;
    - in sandbox mode, consents going to the linked test mobile with `setu-fip-2`.
  - **Setu adapter:** sends `fipId`.

### Changed
- AA consents: `ConsentRequest.fip_ids` (empty by default) and `ConsentTemplate.build_request(fip_ids=...)`.
- `voice_gateway.create_app` takes a `sessions` store (the database by default; `MemorySessions` for tests).
  `VoiceBridge.run()` returns why the session ended.

### Fixed
- **Usage reports could end a voice call:** ADK's events carry usage as `GenerateContentResponseUsageMetadata`
  (`candidates_*`, not the Live API's `response_*`). This was found on a real session; the meter reads both shapes,
  and a usage report it can't read is logged and estimated instead of ending the call.

### Measured (2 Dec 2026, live `gemini-3.8-live` through the gateway, 6 sessions)
- **Usage is reported once per turn**, and its prompt counts include the accumulated context. In a two-turn
  barge-in session the second report re-billed the first turn's 140 input-audio tokens (325 in total), while output
  tokens did not accumulate. So summing per-turn reports follows Google's per-turn billing.
- **Cost:** a one-turn session (about 16 s of audio in, 8–9 s out) cost $0.0040–0.0043 by reported usage. An
  interrupted turn sent no usage report and was estimated.
- **Logs:** the trace ID appeared in every session line, in Cloud Logging's format.

### TODO(verify)
- Setu's sandbox test mobile: `config/rules/demo.yaml` uses 9999999999, from Setu's examples. Whether Setu's sandbox
  texts its own sign-in OTP to that number is not documented; FIP-2's OTP is static.

## FinSaathi Voice G6: FinSaathi for frontline staff on Agent Engine and Gemini Enterprise

### Added
- **Staff agent** (`gemini/agent_engine/finsaathi_staff`): one ADK agent with two tools for a hospital billing desk or
  an insurer helpline, with no sub-agent hops (the Gemini Enterprise latency guidance).
  - `look_up_case` finds a family's case by the reference they give (`SAATHI-` and 20 characters) and returns the role's
    figures, each with source, source_ref and observed_at.
  - `prepare_preauth_draft` saves the desk's details and builds the NHCX pre-authorisation without sending it.
  - There is no write tool. Nothing the agent can call approves, files, sends or pays: the family still approves on
    their own device with a spoken confirmation and a device signature (G4).
  - **Amount guardrail:** after each tool call the agent remembers the amounts in the result. A reply that states a
    rupee amount no tool returned is replaced before staff see it.
  - Model calls go to the `global` endpoint (`gemini-3.8-flash`). Calls to saathi-api are bounded (a 10 s timeout and
    one retry, for reads only).
  - The package imports nothing from the repo, so Agent Engine can unpickle it from its requirements alone.
- **Staff endpoints on saathi-api** (`/staff/me`, `GET /staff/cases/{reference}`,
  `PUT /staff/cases/{reference}/preauth-draft`). They are read and draft only.
  - **Who may call:** the agent forwards the staff member's own Google access token, which Gemini Enterprise obtains
    through our OAuth client. saathi-api checks it with Google's tokeninfo endpoint (token in the POST body, cached
    until expiry) and requires all of the following:
    - the token was issued to `STAFF_OAUTH_CLIENT_ID`;
    - it carries the email scope, with a verified address;
    - the address is in `SAATHI_STAFF` (`email=role`).
  - A family sign-in does not open these routes.
  - **What each role sees** is set in `config/rules/staff.yaml`:
    - The desk sees the estimate, the cashless cover and the family's pay-now amount.
    - The helpline sees the estimate, the cover and the sum insured.
    - Both see the insurer's pre-auth and eligibility answers and a filtered timeline.
    - Neither sees bank balances, bills, loans, the gap or the options the family chose between.
    - Only hospital-bill cases are shown.
  - **The draft:** it uses the plan's estimate as the amount, is built with the same `fhir.preauth_bundle`, and is
    checked against the NRCeS ClaimBundle profile. While the plan awaits approval, it is re-planned so the family's
    approval sends this request over NHCX. Once the claim has been sent, a new draft is refused.
  - **Records:** every view and draft is audited (`staff.case_viewed`, `staff.preauth_draft_prepared`, tool
    `staff:<role>`). The family's timeline shows "Hospital billing desk opened this case" (once per staff member) and
    "Cashless request prepared by the hospital desk".
- **Case reference for families:** the reference is now in the case view and shown on the case page on the website and
  in the app (English, Hindi, Marathi), so families can read it out at the desk.
- **Deploy** (`gemini/agent_engine/deploy.py`, `make agent-engine-deploy API_URL=...`):
  - deploys `AdkApp` with `agent_engines.create`, or `update` when an engine named "FinSaathi staff" already exists;
  - pins google-adk, google-cloud-aiplatform and cloudpickle (and google-genai, httpx and pydantic) to the versions
    installed locally;
  - ships the package with `extra_packages` and the settings as `env_vars`, and refuses an API URL that isn't HTTPS;
  - finishes with a smoke turn, and writes the resource name to `data/agent_engine/deployed.json` (git-ignored).
- **Registration** (`gemini/agent_engine/register.py`, `make gemini-enterprise-register APP=...`), following
  "Register and manage ADK agents hosted on Agent Runtime":
  - creates the `serverSideOauth2` authorization resource. The authorization URI follows the doc's template, the
    scopes are `openid` plus the email scope, and the client id and secret come from the environment or `.env`, never
    from arguments;
  - registers the agent with `adkAgentDefinition.provisionedReasoningEngine` and
    `authorizationConfig.toolAuthorizations`, or updates it with PATCH when an agent of the same name exists;
  - lists and deletes agents;
  - checks the app and Agent Engine locations against the doc's table.
- **Dependencies:** the `gemini` extra adds `google-cloud-aiplatform[agent_engines,adk]==2.10.0` and
  `cloudpickle==3.1.3`.
- **Tests:**
  - **API (`tests/integration/test_staff_channel.py`):**
    - each role's view and that no bank data reaches it;
    - every refusal: no token, forged, another client, not listed, unverified, no email scope, not configured;
    - unknown references;
    - that staff routes are read and draft only;
    - a conforming draft that creates no action, approval token or exchange message, and that only the family's
      approval sends.
  - **Agent (`tests/unit/test_staff_agent.py`):**
    - real ADK turns with a scripted model and a fake saathi-api: the token comes from session state, an unsupported
      amount is replaced, and nothing is fetched without a token;
    - pickling round trip;
    - the deploy pins;
    - the registration requests, against the doc.

### Changed
- `nhcx.save_details` records frontline staff as well as the person who raised the case.

### Deployed (2 Dec 2026)
- **Agent Engine:** `projects/777867108299/locations/us-central1/reasoningEngines/2331412426995531776` ("FinSaathi
  staff"), with the staging bucket `gs://finsaathi-516411-agent-engine`.
- **Smoke turn on the deployed engine, without a staff token:** the model called `look_up_case`, got `not_signed_in`,
  and asked the user to authorise FinSaathi.
- **API URL:** deployed with `https://saathi-api.invalid`, because saathi-api has no public URL yet (Cloud Run is not
  enabled). Re-running `deploy.py --api-url <Cloud Run URL>` updates this engine in place.
- **Discovery Engine API:** enabled.
- **Not done yet:** the authorization resource and the Gemini Enterprise registration. They need a Gemini Enterprise
  app (created in the console, with a Standard or Plus licence for whoever registers, since Frontline licences give no
  agent-creation quota) and the OAuth Web client with the two redirect URIs.

### TODO(verify)
- The staff token's key in session state: the bare authorization id with google-cloud-aiplatform 1.126 or later
  (adk-python#3274 and Google's Snowflake blog; the registration doc doesn't say). `temp:<id>` is also accepted.
- The doc gives no update call for authorization resources: `register.py` leaves an existing one unchanged.

## FinSaathi Voice G5: voice bench under stress and noise

### Added
- **Voice bench** (`gemini/voice-gateway/tests/voice_bench`, `make voice-bench-plan`, `make voice-bench`). It plays
  recorded utterances through the gateway's real WebSocket (`/ws/voice`) in real time, in 100 ms frames.
  - **Noise:** each recording is mixed into a noise bed at a set speech-to-noise ratio (clean; hospital corridor,
    traffic and crowded room at 20, 10 and 0 dB). The background keeps playing after the speech, so the gateway's own
    end-of-speech detection decides when the turn ends.
  - **Latency:** end of speech (known from the recording) to the first audio byte, timed on the client and kept
    next to the gateway's own timing.
  - **Early replies ("cut in early"):** replies that start before the speaker finishes are counted separately and
    left out of the latency percentiles.
  - **Details heard:** whether the gateway's transcript of the speaker contains the amount, relation, hospital and
    intent.
  - **Read-back:** whether the agent states the expected details and names no other amount or hospital, so a
    correction read back with the superseded value fails. After a barge-in, only the corrected detail is required.
  - **Barge-in:** whether the gateway sent `interrupted`, and how long after the speaker started.
  - **Reports:** a Markdown report and per-run and summary CSVs, grouped by language and noise level and by
    stressed style, with p50 and p95. `run --publish` writes `docs/VOICE_BENCH.md` and `docs/voice_bench/*.csv`, and
    refuses if any speaker or noise bed is synthetic.
- **Recording script** (`manifest.yaml`): 96 lines with the details each should yield. That is 20 per language
  (English, Hinglish, Hindi, Marathi), plus a stressed set for each language: fast, emotional, self-correcting, and
  barge-in with a second clip that talks over the agent.
  - Recordings go in `data/recordings/<speaker>/<id>.wav`, used only for speakers listed with `consent: true`.
  - `data/` and `out/` are git-ignored.
  - Vocabularies for relations, hospitals and intents in all four languages are in `bench.yaml`.
  - Scoring reuses the deterministic amount parser from G4.
- **`synthesize`:** a labelled synthetic smoke set, spoken by Gemini TTS voices (`gemini-3.8-flash-tts`), plus
  synthetic noise beds (babble from TTS chatter, brown-noise traffic, a corridor with monitor beeps).
  - The TTS speaks any style instruction aloud, so lines are plain text: "fast" is sped up 1.3×, and "emotional" is
    plain speech that only volunteers can provide properly.
- **Amount parser:** now reads Marathi and Hindi inflected scale words ("दोन लाखांचं"), Hinglish "do lakh" (only
  before a scale, so "kar do" stays words), and Hinglish 75 and 85.
- **Tests:** every scripted line must score correctly from its own words, so a scoring gap can't count against the
  system. Also covered: mixing hits the requested SNR, percentiles, scoring, and full runs through the real gateway app
  with a scripted agent (latency, barge-in, an early reply).

### Measured (synthetic smoke run, 2 Dec 2026; not the benchmark)
Two Gemini TTS voices, 48 utterances, 240 runs against live `gemini-3.8-live` from a Windows laptop in India, three
sessions at a time:
- Clean audio: end of speech to first audio p50 1,600 ms, p95 1,751 ms; every detail heard; read-back correct in
  81% of runs.
- Traffic at 0–10 dB and crowd at 10 dB: p50 about 1,410 ms with every detail heard, so these noises had no visible
  effect.
- Crowd babble at 0 dB: the gateway cut in before the speaker finished in 29% of replies (67–86% for fast, emotional
  and self-correcting speech). The amount was heard in 62% of runs and read-back was correct in 44%.
- Barge-in: stopped in 100% of runs, about 430–530 ms after the speaker started, except in 0 dB babble (25%).
- The gateway's own timing (median 0–5 ms) shows its end-of-speech signal arrives with the reply, which is why the
  bench times from the client.
- End-of-speech sensitivity `high` made no difference to latency (p50 1,606 vs 1,611 ms on the clean lines).
- 11 runs in the first pass failed with Live API abnormal closures (1006) in one window of a few minutes. A rerun of
  the same lines succeeded.

## FinSaathi Voice G4: strict approvals (plan §5)

### Changed
- **Every write tool needs a single-use approval token.** The tool gateway runs a write only with a token bound to
  exactly that intent: same tool, arguments, case, caller and idempotency key, signed off by the right person. The
  token is consumed atomically and recorded on the action (`actions.approval_token_id`). An approval record alone,
  as created by the old one-tap approval, authorises nothing any more. Write tools must declare what an approval of
  them commits to (`ToolSpec.intent`), or the registry refuses to build. All eight write tools do.
- **All four journeys now prepare first, then execute on a signed approval:** Money SOS, Scam SOS, money owed
  disputes and appeals sent to the insurer.
  - `POST /cases/{id}/approve`, `/fraud/sos`, `/money-owed/{id}/raise` and `/appeals/{id}/approve-send` keep their
    response bodies and add `approval`.
  - The actions run in `POST /approvals/{id}/signature`, whose `result` is the body those endpoints used to return.
  - The old `method` field is ignored.
  - Appeal stages that only prepare a complaint for the user to file, and Scam SOS with no account to block, still
    complete at once.

### Added
- **The approval protocol** (`core/approvals`, `/approvals`; rules in `config/rules/approvals.yaml`):
  - Intents: canonical intents with exactly the plan's fields, and their SHA-256 hashes (migration `0017`). One
    approval covers one or more intents through a bundle hash.
  - Read-back: built by code, with amounts formatted by code.
  - Loans: the Key Fact Statement must be acknowledged first.
  - Spoken confirmation, checked by code (`core/approvals/spoken.py`): an approval phrase in English, Hinglish, Hindi
    or Marathi, no negation, and exactly the plan's amounts. Amounts are read from Indian or Western digits,
    Devanagari digits, number words in each language, Indian scales, and fractions such as डेढ़ लाख. A wrong,
    missing or extra amount is refused, and after five attempts the approval is cancelled. The transcript is stored
    encrypted with its hash and the audio's hash.
  - Device signature: over `saathi-approval-v1\n<bundle hash>\n<challenge>`, with a fresh 120-second challenge,
    verified against the registered public key.
  - Tokens: one random token per intent, single use, valid 120 seconds, stored only as a hash.
  - Audit: every step is in the audit ledger (`approval.prepared`, `kfs_acknowledged`, `spoken`, `signed`,
    `executed`, `refused`), including the intent hashes, transcript and audio hashes, signature hash, device ID and
    token IDs.
- **Device keys** (`/approvals/devices`):
  - Android Keystore and iOS Secure Enclave keys: EC P-256, as SPKI DER or the iOS X9.63 point. Registration needs a
    signature over a registration challenge, which proves the key and its biometric.
  - WebAuthn passkeys with user verification required, verified with `webauthn` 3.0.1. A passkey signs SHA-256 of the
    same payload a phone key signs. New settings: `WEBAUTHN_RP_ID`, `WEBAUTHN_RP_NAME`.
- **Family rule:** a member can approve claims within their scopes (checked when the approval starts and again at
  the write). Money from the owner's own account needs the owner's approval on the owner's device: the approval names
  the owner as `required_approver`, and anyone else's confirmation or signature is refused and audited.
- **Voice:** when an approval is waiting for the user's spoken confirmation, the voice gateway sends their final
  transcript to the same deterministic check (never to the model). It then sends the client an `approval` message
  and gives the agent a short system note to ask for the biometric or read the confirmation again.
- **`core/approvals/softdevice.py`:** a software signing key that drives the protocol over HTTP, for tests, the
  scripted demo run and the mobile fixture exporter. The demo now shows a wrong amount being refused before the
  correct approval.
- **Website:** an approval sheet (`src/approvals/`) walks through the KFS, the spoken confirmation and the passkey.
  - Spoken step: live voice; it listens for the gateway's `approval` message and polls the approval, with typed text
    only in dev builds.
  - Passkey step: registered through WebAuthn, then used to sign.
  - It handles cancelled, expired and owner-must-approve cases.
  - Settings lists approval devices.
  - All four journeys use it, and a refused signature no longer triggers a session refresh and resend.
- **App:** an approval sheet with the same steps, using a native key plugin (`in.finsaathi.app/approval_keys`).
  - Android: `ApprovalKeys.kt`, an EC P-256 Keystore key requiring user authentication and BiometricPrompt with
    `BIOMETRIC_STRONG`, plus key attestation and a StrongBox attempt.
  - iOS: `AppDelegate.swift`, a Secure Enclave key with `.biometryCurrentSet`.
  - More has an "Approval devices" page. The old tap-to-approve widget is gone.
  - Android plugin modules now compile against API 36 at least, which fixes the debug APK build broken by
    `flutter_pcm_sound` (API 33).
- **Tests:** a wrong amount spoken, a replayed token, an expired token, a token for a different action, a family
  member approving a parent's money, and a write without a token are all rejected. A correct approval executes each
  action once, and approving again replays the results. Also covered: replayed signatures, KFS order, device-key
  proofs, other users' devices, a passkey approval through a software authenticator, a tampered assertion, and the
  spoken matcher in four languages.

## FinSaathi Voice G3 fallback: standards-compliant claim exchange (sandbox access pending)

### Added
- **Local claim exchange** (`gemini/claims_exchange`, `make dev-claims-exchange`, the `claims-exchange` service on
  :8404):
  - It stands in for NHCX while sandbox access is pending, on the sandbox's own paths: the ABDM-style session token,
    `/fetch/certs`, `/v1/coverageeligibility/check` and `/v1/preauth/submit`.
  - Saathi's NHCX client runs against it unchanged.
  - It checks what NHCX documents: the participant's session token, sender equals the authenticated caller, a
    registered recipient, a unique `api_call_id`, and the algorithms.
  - It routes on the protected header without decrypting.
  - Its payer participant decrypts with its own key, validates the bundle, answers from the synthetic fixtures, and
    seals the answer to the provider's registered certificate.
  - Callbacks carry an RS256 JWT signed by the exchange, so the API verifies the caller, unlike the in-process
    offline exchange.
  - Keys are generated on first start into a git-ignored folder.
  - Every fact says "Standards-compliant claim exchange (sandbox access pending)".
  - `NHCX_TARGET=local` selects it (the default in the Docker stack); `NHCX_TARGET=sandbox` switches to the real
    sandbox once credentials arrive.
- **NRCeS profile checks** (`config/fhir/nrces_profiles.json`, built by `scripts/build_nrces_profiles.py` from the
  official `ndhm.in` 6.5.0 package in the FHIR registry; `integrations/nhcx/profiles.py`):
  - What it checks: required and prohibited elements, fixed and pattern values, Bundle entry slices, and that each
    declared profile exists.
  - The synthetic payer refuses bundles that fail it, or that break the NHCX rules (item IDs `PAYR-1027`,
    practitioner HPR ID `PAYR-1083`, one focal insurance, the CLN case number, net and total arithmetic).
  - An optional HAPI FHIR validator (`--profile fhir-validator`) can run full validation.
- `scripts/nhcx_sandbox_check.py` now checks whichever target is configured. Over real HTTP against the local
  exchange, the session token, both certificates and our key all checked OK.

### Fixed
- **Bundles now conform to the NRCeS profiles:**
  - They declare `ClaimBundle` and `CoverageEligibilityRequestBundle`, which answers a G3 `TODO(verify)`.
  - Eligibility requests carry the mandatory `enterer` (the doctor's `Practitioner`).
  - Identifier type codings carry the displays the profiles require.
  - `Location` no longer claims an NRCeS profile that does not exist.
  - The synthetic payer's answers are profile-compliant too: ClaimResponse with type, patient and insurer, and
    echoed parties.

## FinSaathi Voice G3: cashless pre-authorisation over NHCX (provider side)

### Added
- **NHCX client** (`integrations/nhcx/`), built from docs.abdm.gov.in/docs/nhcx/v1 and the NRCeS FHIR R4 profiles
  as NHCX applies them (read 1 Dec):
  - ABDM gateway session token (`POST /api/hiecm/gateway/v3/sessions` with `REQUEST-ID`, `TIMESTAMP`, `X-CM-ID`),
    reused until about 18 of its 20 minutes, retried once with a fresh token on a 401, and sent as `bearer_auth`.
  - Recipient keys from the participant registry (`/fetch/certs`): certificate or bare public key, cached 24 hours,
    fetched again once on `PAYR-1001` (a rotated key).
  - Compact JWE with `RSA-OAEP-256` and `A256GCM` (`jwcrypto`), with the `x-hcx-` envelope in the protected header.
  - FHIR bundles for `CoverageEligibilityRequest` (all four purposes) and the pre-authorisation `Claim`
    (workflow 12), and readers for `CoverageEligibilityResponse` and `ClaimResponse` that follow the reference's
    rules (outcome read with the claim-level reason, totals by category, items by sequence, `allowedMoney` as the
    cover left). Amounts stay `Decimal` until they are written to the wire.
- **NHCX on Money SOS** (`core/claims/nhcx.py`). Two gateway tools: `nhcx.check_eligibility` (read, needs
  `view_policy`) and `nhcx.submit_preauth` (write, needs `raise_claim`, a fresh approval and an idempotency key). Once
  the hospital's details are saved for a case (`PUT /cases/{id}/nhcx/details`, stored encrypted) and NHCX is set up,
  the plan sends the cashless request over NHCX instead of `insurer.submit_cashless_request`, for the estimate the
  decision engine planned with.
- **Callbacks** in the 2.0 API at `/nhcx/v1/coverageeligibility/on_check`, `/nhcx/v1/preauth/on_submit` and
  `/nhcx/v1/error`. Each delivery gets the documented 202 receipt. Callbacks are idempotent on `x-hcx-api_call_id`,
  matched to our request by correlation id, checked for our recipient code, stored whole, and still receipted if
  processing fails.
- **Payer answers mapped into the case:**
  - Eligibility becomes a `coverage_eligibility` fact (in force, cover left, documents needed).
  - Acknowledged, queried, approved and rejected pre-authorisations update the case timeline, its status and a
    `preauth_status` fact with the conditions.
  - An approval or rejection becomes the `cashless_approved` fact with NHCX as its source. If the amount differs from
    the plan's, Money SOS re-plans pay-now and the gap through `core.decision`. Steps already carried out (such as
    the payment link) are not offered again, and the case goes to `needs_review`.
- **Message ledger:** every NHCX message sent or received is an `nhcx_messages` row (migration `0016`) with its IDs,
  workflow, status and outcome in the clear, and its FHIR content encrypted. Each row points to an `nhcx.sent` or
  `nhcx.received` audit entry whose hash covers those fields. See `GET /cases/{id}/nhcx/messages`.
- **Offline exchange** (`INTEGRATIONS_MODE=offline` only, refused in production): a local stand-in with a synthetic
  payer that answers from the policy fixtures through the real JWE and callback path, like the sandbox's dummy payer
  (acknowledge on 20, decide on 21 or 23). Its facts are labelled "Offline exchange (synthetic payer)".
- **`scripts/nhcx_sandbox_check.py`** (`make nhcx-sandbox-check`): checks the ABDM session token, both certificates
  and that our private key opens messages sealed to our registered certificate. It sends no claim and refuses
  non-sandbox hosts.

### Changed
- **Case facts:** facts replaced by a re-plan now point to their replacement (`superseded_by`). The case view shows
  the current one of each kind, since timestamps tie under a frozen fixture clock, and flags the replaced ones.
- **Settings:** the NHCX settings are now `ABDM_CLIENT_ID`, `ABDM_CLIENT_SECRET`, `NHCX_PARTICIPANT_CODE`,
  `NHCX_PRIVATE_KEY_PEM`, `NHCX_PAYER_CODE`, the sandbox base URLs and the callback-key settings (`.env.example`).
  `NHCX_BASE_URL` is gone. Without NHCX credentials, Money SOS behaves exactly as before.
- **Callback verification:** NHCX signs its callbacks with an RS256 JWT but publishes neither the key nor the
  header. Until `NHCX_CALLBACK_PUBLIC_KEY_PEM` is set, callbacks are accepted and marked unverified (in
  `nhcx_messages`, the audit log and `caller_verified` on every fact). Production refuses to start NHCX without the
  key.

## FinSaathi Voice G2: live Account Aggregator through Setu's sandbox

### Changed
- **The AA sandbox is the default:** `INTEGRATIONS_MODE` (shared with `gemini/`, default `sandbox`) now chooses the
  2.0 API's AA provider. `sandbox` uses Setu, and `offline` uses the mock as a fallback only, refused in production.
  An explicit `AA_PROVIDER` still wins, so Render (`AA_PROVIDER=mock`) and the tests are unchanged. Without Setu
  credentials, AA calls now fail with a message that names the missing settings and the offline fallback.
- **Setu adapter checked against the docs** (`integrations/aa/setu.py`, read 1 Dec): base URLs, paths, the consent
  body and context keys, session data, account statuses and both notification payloads match. Setu decrypts FI
  data itself with `format: json`, so no key exchange is needed. **Fixed:** the access token came from an outdated
  endpoint. It is now `POST /users/login` with `client: bridge` and `grant_type: client_credentials`, reading
  `access_token`; refresh follows the JWT's `exp`, and a 401 still forces a new token. Refused credentials are a
  clear `AAError`, not a private exception. `SETU_TOKEN_URL` is now optional.

### Added
- **Evidence tool for the agents:** `check_bank_balance` on the `evidence` specialist
  (`gemini/agents/finsaathi/tools.py`, `gemini/integrations/aa/evidence.py`). It returns balances and bills due
  from consented data through the 2.0 API's tool gateway, so it needs an active consent used by Money SOS, the
  owner's `view_accounts` permission for a family member, and an audit entry on every allow and deny. Every figure
  carries its source; each bill's spoken date (`due`) is formatted in code, after a live run where the model gave
  5 Dec 2026 the wrong weekday. The voice gateway puts the signed-in user's id in each session's state. The
  voice-gateway and agents images now carry the API's packages, and in Docker they share its database.
- **`scripts/setu_sandbox_check.py`** (`make aa-sandbox-check`): checks the Bridge credentials (`--token-only`), or
  runs consent, the consent screen (Setu FIP-2, OTP 123456), approval, a data session and the fetch by polling. It
  needs no public webhook URL and writes nothing to the database.
- Measured on 1 Dec with real `gemini-3.8-live` against the Rahul fixture data (offline AA): "What is my bank
  balance…?" by voice got "seventy-one thousand rupees … EMI of fourteen thousand two hundred rupees", matching the
  gateway's figures, about 11 s after the end of speech (the specialist adds two text-model round trips).

## FinSaathi Voice G1: live voice in the website and the app

### Changed
- **Speaking to Saathi is now a live conversation** through the voice gateway (`WS /ws/voice`), replacing
  record-a-clip-then-`POST /speech/transcribe`. It covers Money SOS and the Saathi chat in the website and the app,
  Home's hold-to-talk Money SOS (now opens the chat talking) and the home-screen widget (`/sos?mic=1`). The microphone
  runs with echo cancellation, noise suppression and automatic gain control (Android: voice-communication source in
  communication mode) and streams 100 ms frames of 16 kHz PCM. The agent's voice plays as it arrives and stops at
  once when the user talks over it. A live transcript shows both sides, with the gateway's measured reply time.
  "Use what I said" puts the user's words into the form with the existing "check this is what you said" hint, so
  Money SOS still opens cases from text the user has seen. Read-aloud ("Listen") is unchanged.
- **Push-to-talk** for very noisy places: a switch reconnects with `vad=manual`, and a hold button (pointer,
  keyboard, or screen-reader tap to start and stop) sends `activity_start`/`activity_end`, so only audio said while
  holding goes out. Switching during a conversation starts a new one on the server.
- **Separate live voice consent** (en/hi/mr), asked before the first conversation: audio streams to Google's
  Gemini on Google Cloud, which may process it outside India, and Saathi keeps neither audio nor transcript. Settings
  shows and withdraws it (website Settings card, app More switch); the read-aloud consent is untouched.

### Added
- Website: `src/voice` (PCM resampling and framing, an AudioWorklet in `public/voice/pcm-capture.js`, a gapless
  player, the `useLiveVoice` hook and `LiveVoicePanel`). The Vite dev proxy and nginx forward `/ws/voice` to the
  gateway (`SAATHI_VOICE_URL`, `SAATHI_VOICE_UPSTREAM`; the Docker stack sets it), with an optional
  `VITE_SAATHI_VOICE_ORIGIN`.
- App: `core/live_voice.dart` (record's PCM stream, `flutter_pcm_sound` playback, a pinned WebSocket with the
  access token as a header), `LiveVoiceController`, and the live voice sheet. New dart-defines `SAATHI_VOICE_URL` and
  `SAATHI_VOICE_CERT_PINS`. The Android manifest now has `MODIFY_AUDIO_SETTINGS` (granted at install).
- Measured on 1 Dec through the website's dev proxy to the real gateway and `gemini-3.8-live`: a 9.6 s spoken
  English request got a read-back reply 686 ms after the end-of-speech signal (gateway), and 1,480 ms after the last
  frame was sent (client).

### Removed
- The website's `useVoice` and `api.transcribe`, and the app's `VoiceRecorder`. The API's `/speech/transcribe` is
  unchanged.

## FinSaathi Voice: text and voice on both credential routes

### Fixed
- **Text calls on gcloud credentials returned 404:** `gemini-3.8-flash` is served only in `global` (404 in
  `us-central1` and `asia-south1`), while `gemini-3.8-live` needs a region (`global` refused it). The new
  `GEMINI_TEXT_LOCATION` (default `global`) sends text calls there when using gcloud credentials, and Live sessions
  keep `GOOGLE_CLOUD_LOCATION`. With `GOOGLE_API_KEY`, text calls still use the express endpoint with no location.
  Verified against `finsaathi-516411` on 1 Dec with the key and with gcloud credentials. On each, a text turn
  through the agent stack answered, and a spoken Hinglish request through the gateway got a read-back reply. The
  first reply audio came 632 ms (key) and 711 ms (gcloud) after the end-of-speech signal.
- Removed the `TODO(verify)` on Live API voice activity signals: `gemini-3.8-live` sent them in every run with no
  extra session config.

## FinSaathi Voice: one speaking agent on the voice channel

### Changed
- **Voice no longer hands the call between agents:** `build_voice_agent` makes one agent on `GEMINI_LIVE_MODEL`.
  It handles intake, the read-back and the guardrail rules itself, and calls `evidence`, `planner` and `action` as
  ADK `AgentTool`s on `GEMINI_MODEL`. The voice rules are now part of its instruction, so `GlobalInstructionPlugin` is
  gone. Before, each `transfer_to_agent` opened a new Live connection: through the gateway, the first reply audio came
  4.7-6.5 s after the Live API's end-of-speech signal (2 runs), and the agent skipped the read-back. Now it comes
  568-580 ms after that signal (4 runs, English and Hinglish, `gemini-3.8-live` in `us-central1` against
  `finsaathi-516411`, measured on 1 Dec), and the agent read back the hospital, amount and relation every time. The
  text channel (`root_agent`) keeps the orchestrator with sub-agent hand-offs.

## FinSaathi Voice: Vertex AI API keys and honest credential checks

### Added
- **`GOOGLE_API_KEY`** (optional): a Vertex AI express-mode key bound to a service account, used instead of gcloud
  ADC, or a Gemini Developer API key when `GOOGLE_GENAI_USE_VERTEXAI=FALSE`. Every agent's ADK `Gemini` model
  passes it explicitly, because in Vertex AI mode an environment project would otherwise override an environment key.
  Voice agents add `GOOGLE_CLOUD_LOCATION`, since a `gemini-3.8-live` session in `global` was refused ("Invalid
  resource field value"). Text agents use the global express endpoint, because a regional one has no project to bill
  and answers 403 `CONSUMER_INVALID` ("Permission denied on resource project None"). With no key, nothing changes:
  the SDKs use ADC. Measured against `finsaathi-516411` on 1 Dec: text and Live voice both work with the key.

### Fixed
- **Vertex AI health was optimistic:** `/health` on voice-gateway and agents reported Vertex AI as configured
  whenever `GOOGLE_CLOUD_PROJECT` was set. It now also requires credentials: an API key, a
  `GOOGLE_APPLICATION_CREDENTIALS` file, the gcloud ADC file, or Cloud Run. It checks for these without
  `google.auth.default()`'s metadata-server probe, which took 12 s locally. Voice refuses to start (close 1013)
  for the same reason, rather than failing mid-call.

## FinSaathi Voice G1: Gemini Live voice gateway

### Added
- **`WS /ws/voice`** (`gemini/voice-gateway`): streams 16 kHz mono PCM from the client to a Gemini Live API session
  through ADK's live runner (`Runner.run_live`), so the FinSaathi orchestrator and its sub-agents run inside the
  session on `GEMINI_LIVE_MODEL`. It streams the agent's 24 kHz PCM back, along with JSON messages for user and agent
  transcripts, voice activity, barge-in (`interrupted`, so the client drops queued audio) and `turn_complete`. The full
  protocol is in `voice_gateway/bridge.py`.
- **Sign-in:** the same access tokens as the 2.0 API, sent as `Authorization: Bearer` or, from browsers, the
  `saathi.bearer` subprotocol. `X-Saathi-User` works outside production only. Close codes: 4401 not signed in, 4400 bad
  settings, 1013 voice not configured, 1011 voice session failed. Each ADK session is deleted when its socket closes.
- **Barge-in and voice activity detection:** the user's speech interrupts the reply. Start and end sensitivity,
  prefix padding and silence come from `VOICE_VAD_*`, with per-connection overrides (`?vad_start=`, `?vad_end=`).
  `?vad=manual` is push-to-talk, using `activity_start`/`activity_end` messages. Session resumption carries a
  conversation past the Live API's 10-minute connection limit.
- **Languages and read-back:** a voice instruction, added to every agent with ADK's `GlobalInstructionPlugin`, limits
  speech to English, Hindi, Marathi and Hinglish. It makes the agent read back every amount, relation and hospital
  name, ask the user to repeat when unsure, and never work out an amount. Input transcription gets a vocabulary of
  relations and claim terms.
- **Per-turn timings:** each agent turn logs `speech_end_to_first_audio_ms` (gateway-observed), the end-of-speech
  signal it used (push-to-talk release, typed text, Live API voice activity end, or final transcript), reply length,
  tool calls and whether it was interrupted. The logs carry no transcript text. The same timing goes to the client in
  `turn_complete`.

### Changed
- The orchestrator is built by `build_root_agent(model)`: the text channel runs it on `GEMINI_MODEL`, and voice runs
  the same tree on the Live model, since every agent that speaks under `run_live()` needs one.

## FinSaathi Voice G0: the Gemini workspace

### Added
- **`gemini/` workspace** (docs/GEMINI_PROTOTYPE_PLAN.md): `voice-gateway/` (FastAPI, for the Gemini Live WebSocket in
  G1), `agents/` (the ADK `finsaathi` orchestrator with `intake`, `evidence`, `planner`, `action` and `guardrail`
  sub-agents, no tools yet, served by ADK's FastAPI server), `approvals/`, and `integrations/` with `aa/` and `nhcx/`.
  Each service has its own Dockerfile (non-root, `PORT` from Cloud Run) and answers `GET /health` with the
  integrations mode and the names of any settings it still needs. It never shows their values and never calls a
  provider.
- **Settings** (`gemini/settings.py`, `.env.example`): `INTEGRATIONS_MODE` (`sandbox` by default; `offline` is refused
  in production), `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_REGION` (`asia-south1`), `GOOGLE_CLOUD_LOCATION` for Vertex AI,
  `GEMINI_MODEL` (`gemini-3.8-flash`), `GEMINI_LIVE_MODEL` (`gemini-3.8-live`), and NHCX sandbox placeholders. The AA
  sandbox reuses the existing `SETU_*` credentials.
- **Running it:** `make dev` now also starts the four services on :8400–8403 (`infra/docker-compose.gemini.yml`,
  gcloud Application Default Credentials mounted read-only). `make dev-gemini` runs them without Docker, and
  `make check-gemini` starts them, checks every `/health` and stops them (also in CI, which now builds and smoke-tests
  each image too). `make install-py` installs the new `gemini` extra (`google-adk==2.15.1`, `google-genai`).

## Pasted SMS without a sender; the What if 30 days and goal rows; nudges that match What if

### Fixed
- **SMS without a sender (C3):** a pasted bank SMS with no sender ID (or one no bank lists) is read from its text
  alone: every bank's templates are tried, and when several fit, the bank the text names (`cues` in
  `config/ingest/sms_patterns.yaml`) wins, then the match reading more fields, then the longer match. A generic
  match takes the bank the text names, else that of another SMS in the batch with the same account ending. The
  101-SMS fixture with every sender stripped reads all 72 transactions exactly, with no OTP or offer taken for one;
  Priya's 18 pasted transaction SMS all parse. The sender is optional in `POST /imports/sms` and the website says so.
- **What if, the next 30 days (C7):** the day-by-day view starts today on the app clock; an older balance is carried
  forward to today first, and only the days shown are judged for a shortfall. A run that never goes short says
  "No shortfall in the next 30 days" (`shortfall.short` is false) instead of a red "Short by up to ₹0".
- **What if, goal rows (C7):** each goal's `baseline.monthly` and `scenario.monthly` are the money going to it in
  `monthly_month` (the first month the change reaches it, else next month), each with a fact; the website shows
  these instead of the last projected month, which is ₹0 once a goal is funded.
- **Nudges and What if agree (C8):** a nudge's option now opens What if with this month's projected overspend and
  the cut (freed money to the goal it names), and its figures are read from that What if's own simulation, so the
  goal that "slips 1 month" is the one What if shows coming back on plan. The text says so ("it brings your Goa trip
  goal back on plan", en/hi/mr).

## Live sign-in on the SQLite demo deployment

### Fixed
- **Sign-in failed with a 500 while demo data loaded:** on SQLite (the Render demo), "Load the Priya demo data" held
  the database's only write lock for over a minute while it parsed her 12-month PDF, and every code request in that
  time failed after Python's 5 s lock wait. The seed now parses her statements before its first write (and once per
  process), SQLite waits up to 30 s for the lock and runs in WAL mode, a still-locked database answers `503`
  `{code: "busy"}` with `Retry-After` instead of a bare 500, and a second seed while one runs gets `409`
  `seed_running` at once.
- **Cold starts on the website:** the login page wakes the API (`GET /health`) as it opens, retries sign-in calls
  on a 502/504 or a `busy`/platform 503, says the server is waking up after 6 s, and says it is starting up or busy
  instead of "Something went wrong" if it stays down. The demo-data buttons show that loading is in progress and
  hold sign-in until it finishes.

## Website: a calmer, grouped sidebar

### Changed
- **Signed-in sidebar:** a short primary set (Home, Ask Saathi, Alerts, Cases, Family), then collapsible
  sections (Money, Planning, Borrow & recover) whose open state is remembered and which open by themselves for the
  current page. Account pages (Settings, Data and consents, Help) moved into a menu on the user card. Money SOS is
  a refined raised button with the red mic chip, still at the top and still opening the Saathi chat. Even 36px rows,
  quiet count badges, a hover-only thin scrollbar and a bottom fade replace the cramped list and the native
  scrollbar. The icon rail (≤1200px) gets floating tooltips; the tab bar (≤768px) gets a More sheet with every other
  page, grouped the same way. Strings in en/hi/mr.

## The demo clock and sign-in; the cancel reminder for a late subscription

### Fixed
- **Cancel reminder (C5):** marking a subscription "not using" now raises the cancel reminder (yearly cost as a
  fact, en/hi/mr text) straight away when its last charge is late (`missed`), as Amazon Prime is in Priya's
  mid-month data. Before, only `active` and `price_changed` subscriptions got one. The reminder still ends once the
  charges have `stopped`, and the daily job keeps exactly one.
- **Sign-in under the demo clock:** tests now pin that sessions run on real time everywhere (the access token,
  the refresh session, and the website's own expiry check), so travelling the demo clock back or forward, before
  or after signing in, keeps people signed in, and expired sessions stay expired. A refused refresh now logs its
  reason, so a sign-out can be traced (for example a refresh token that was already rotated).

## Render: blank or quoted DATABASE_URL

### Fixed
- **Database URL:** a blank `DATABASE_URL` (which a platform can set, overriding the image's fallback) now means
  "unset" and falls back to `SAATHI_DEFAULT_DATABASE_URL`. The API image sets that to the SQLite file in `/data/db`;
  otherwise it is `data/saathi2.sqlite3`. Surrounding spaces and quotes are dropped. The API and Alembic share one
  resolver (`core.config.to_sqlalchemy_url`), so an unusable URL fails both with a message that names the variable
  and shows the scheme and host but never the password. `docs/DEPLOY.md` has a Troubleshooting entry for it.

## The official FinSaathi logo

### Changed
- **Logo:** the official logo and app icon in `docs/Design/` (the companion S and the "finsaathi" wordmark)
  replace the growth emblem everywhere, following the brand sheet: navy on light surfaces, reversed to white on dark
  ones, cyan unchanged.
  - **Website:** `DsLogo` shows the logo SVG (just the S when the sidebar is collapsed) and keeps its `tone`
    cross-fade. An SVG favicon with PNG fallbacks, the Apple touch icon, the manifest icons and `og.png` use it.
  - **Mobile:** the welcome screen shows the reversed logo SVG. The Android adaptive icon is the S on the icon's
    navy (`#0A1F44`), inside the safe zone, with a monochrome layer; legacy and iOS icons, `store/icon-512.png` and
    `store/feature-graphic.png` follow.
  - `apps/mobile/store/render_art.py` draws all of these from the two official files.

## FinSaathi Coach: a personal finance coach with a living money model (C0–C10)

Built from `docs/COACH_BUILD_PLAN.md` on branch `feature/finsaathi-coach`. Everything that was already in
FinSaathi works as before.

### Added
- **Guardrails (C0, C10).**
  - A securities filter checks every answer the LLM writes for users: tickers, ISINs, scheme and fund names, and
    buy or sell phrasing.
  - A new `investment_advice` intent answers with education only, and adversarial prompts in English, Hindi,
    Marathi and Hinglish are tested.
  - A disclosure appears on investment answers, the planner and reviews (`config/coach/policy.yaml`; SEBI
    wording `TODO(verify)`).
- **Statement imports (C1–C3).**
  - **Formats:** bank CSVs (SBI, HDFC, ICICI, Axis, Kotak and a generic layout) and PDF statements (balance
    reconciliation, password-protected files, a review status when totals don't match). Bank SMS can be pasted
    in a batch.
  - **Safety:** each upload has its own consent and an encrypted copy of the file; deleting it removes its
    transactions.
  - **No double counting:** duplicates are removed across sources.
  - **Endpoints:** `/imports`, `/imports/sms`, `/transactions`.
- **Learning categories (C4).** Fix a category for one transaction or for all similar ones, with a preview first.
  The rule is learned and applies to future imports, and deleting it undoes only its own changes
  (`/category-rules`).
- **Subscriptions (C5).** A subscription register with alerts for price changes, missed and stopped charges, new
  and duplicate subscriptions, and a "still using it?" check-in that can turn into a cancel reminder
  (`/subscriptions`).
- **Living profile and budget (C6).**
  - **Profile:** income, fixed costs, variable spending, emergency fund, debts, goals and net worth, each with
    its source.
  - **Overrides:** the user can correct income, rent and the emergency-fund target.
  - **History:** monthly snapshots with "what changed".
  - **Budget:** an editable budget plan (`/profile`, `/budget`).
- **Goal planner and what-ifs (C7).**
  - **Scenarios that combine:** cut a category, change a fixed cost, income or a goal contribution, add a
    one-off expense, or pause a subscription.
  - **Results:** goal dates compared with today's plan.
  - **Saved scenarios** and a "get back on track" planner, labelled as modelling (`/plan/*`).
  - **Chat** understands "what if I cut dining out by 30%".
- **Nudges (C8).** `budget_drift` and `goal_slip` alerts, sent at most once a week per category or goal and
  never during quiet hours, each with a prefilled scenario.
- **Monthly review (C9).** Spending against plan, top changes, subscriptions, goals, emergency fund, health score,
  wins and one scenario to try. It can be read aloud and printed or saved as a PDF, and a "review ready" alert
  arrives on the 1st (`/reviews`).
- **Priya demo.** `POST /dev/seed/priya` and sign-in `+910000000301` / `123456`. `scripts/coach_demo_run.py`
  runs the whole story offline and is part of the test suite.
- **Apps.** Mobile and website screens for Statements, Transactions, Learned rules, Subscriptions, Money profile,
  Budget, What if and Monthly review, with Priya in the demo tools.
- **Readable payees.** Payee names are read from statement narrations for display (`core/signals/payee.py`).
  Sums and grouping are unchanged.

### Database
Migrations 0011–0015. Run `make migrate` before starting the API.

### Tests
Python 1,508, mobile 251, website 179.

## The FinSaathi logo and sign-in limits

### Changed
- **New logo:** the FinSaathi growth emblem replaces the cyan shield.
  - **Website:** `DsLogo` takes `tone`: white on dark surfaces, navy on light. The landing header switches between
    them as it scrolls. Favicons, Apple touch icon, a web manifest and `og.png` all use it.
  - **Mobile:** the welcome screen.
  - **Android launcher:** a navy emblem on white, with a monochrome layer for themed icons. The legacy icons, the
    iOS app icons, `store/icon-512.png` and `store/feature-graphic.png` are drawn by `store/render_art.py`.
- **Sign-in limits:** the code limits (3 per number per 10 minutes, and per address) and the 5-wrong-codes lockout
  now apply in production only, unless `SIGN_IN_LIMITS_ENABLED` says otherwise, so local and demo sign-in never
  waits. Tests keep them on.
- **Login text:** "New to FinSaathi?" in English, Hindi and Marathi.

## Fix: a stale database broke chat and Insights

### Fixed
- **Stale database.** The local database was still at migration 0006, so the chat (0007) and Insights (0010) tables
  were missing. Chat failed with "Saathi couldn't reply" and Insights showed "Not Found" from an API process
  started before M12.
  - The API now refuses to start when the database is behind the code, and says to run `make migrate`
    (`db/schema_check.py`, with tests).
  - `make api` now migrates first.
- **Insights text.** "Spending vs {month}" now shows the month name. Average spending is in whole rupees (no
  "₹86,231.33").
- **Top bar.** The search box no longer wraps onto several lines when the demo-time badge is shown.

## M12: insights and money picture

### Added
- **Insights** (`/insights` in the app, `/app/insights` on the website), with four tabs:
  - **Spending** (`GET /insights`): income, spending by category, savings, the change on last month, "Saathi
    noticed" tips, and a financial health score out of 100 using v1's weights. The score is separate from the
    readiness score.
  - **Net worth** (`GET /net-worth`): deposits, term deposits, mutual funds and equities through the Account
    Aggregator, with loans taken from the credit report. Without the credit report, net worth is left blank rather
    than counting loans as zero.
  - **Credit** (`GET /credit`, `POST /credit/simulate`, `POST`/`DELETE /credit/consent`): Saathi's estimate from 300
    to 900, labelled "not a bureau score", with what-ifs such as paying cards down to 10%. Only a mock bureau exists;
    a real one needs a licensed partner.
  - **What if** (`GET /cashflow/what-if`): salary late by up to 20 days, or a bill skipped. Fixes are ranked by cost,
    with the cheapest plan overall and the cheapest without a new loan. A bridge loan is priced from the M11 lender
    list at the lender's highest rate.
- **Their own consents:** the Account Aggregator templates `insights`, `what_if` and `net_worth`, and a separate
  credit-report consent (migration 0010). Each is read through a gateway tool that serves only that purpose. No
  existing consent was widened, and revoking deletes that consent's data.
- **Saathi** answers spending, net worth, credit score and "what if my salary is late" questions with cards.

### Tests
Python 1060, mobile 178, website 131.

## M15: real voice with Sarvam AI

### Added
- **Speech to text:** Sarvam `saaras:v4` behind the existing speech interface (`integrations/speech/sarvam.py`).
  Select it with `SPEECH_PROVIDER=sarvam` and `SARVAM_API_KEY`; the API refuses to start with `sarvam` and no key,
  and production refuses the mock.
  - Hindi and Marathi screens send `hi-IN` / `mr-IN`. English and Hinglish screens let Sarvam detect the language.
  - Clips are limited to 30 seconds.
- **Read aloud:** `POST /speech/speak`. Up to 1,500 characters, rate-limited per user, with emails, UPI handles and
  ID-like numbers removed before the text is sent. Both apps have a "Listen" button on Saathi's replies; the mobile
  app also has one on the SOS plan.
- **Voice consent:** a one-time dialog explains that audio and text go to Sarvam AI for processing and aren't stored.
  It can be switched off in Settings or More. Each Sarvam call is audited without its content.
- `scripts/sarvam_smoke.py`: a manual round trip (speak, then transcribe), verified against the live service.

### Tests
Python 958, mobile 172, website 128. No test calls Sarvam; tests force the mock even when `.env` holds a key.

## M11: honest loan comparison and "Can I afford it?"

### Added
- **Lender catalogue** (`config/rules/lenders.yaml`): 33 products (personal, car, two-wheeler and home loans) from
  10 lenders, read from each lender's own rate and charges pages on 15 Nov 2026:
  - SBI, HDFC Bank, ICICI Bank, Axis Bank, Kotak Mahindra Bank, Bank of Baroda and PNB;
  - Bajaj Finance, Tata Capital and LIC Housing Finance.

  Each product records its page address and the date checked. Figures the lender doesn't publish are left out and
  marked `TODO(verify)`, never guessed. GST is added to fees quoted without it.
- **Comparison** (`GET /loans/compare`, `GET /lenders`; screens at `/loans` and `/app/loans`):
  - Lenders are ranked by the highest total cost the loan could have: interest at the lender's highest published
    rate plus its highest fee.
  - Each row shows the EMI range, total-cost range, fees, APR and the date checked, with a link to apply on the
    lender's site.
  - The ranking can't take commission, payout or margin fields; a test checks this. FinSaathi earns nothing from
    lenders.
- **Can I afford it?** (`POST /afford`; screens at `/afford` and `/app/afford`):
  - **Ways to pay:** in cash, by saving up, or with a loan at 20%, 10% or 0% down. Home loans use RBI's
    loan-to-value bands.
  - **Result:** an answer of yes, yes with a plan, or not now. Under "Lenders for this loan" it lists the cheapest
    lenders at their highest published rates.
  - **Goals:** the effect on your top goal.
  - **No made-up timelines:** if saving up would take more than 3 years, Saathi says so rather than showing a
    longer plan.
  - **Thresholds** are in `config/rules/affordability.yaml`.
- **Its own consent:** "Can I afford it?" uses bank data only with the new `affordability` consent, through a
  gateway tool that serves only that purpose. Without it, the user types income and spending. Existing consents
  were not widened, and revoking deletes only that consent's data.
- **Saathi** answers "Can I afford a car for 8 lakh?" with a verdict card, and "I need a personal loan of 2 lakh"
  with the three cheapest lenders (new `loan` intent, migration 0009).

### Fixed
- **Money SOS reads only its own consent's data.** With two consents, it was reading Rahul's accounts twice.
- **Scam SOS lists each account once.**

## M10: Goals

### Added
- **Goals** (`/goals` and `/app/goals`): create, edit, pause, complete and delete goals (emergency fund, home,
  vehicle, education, wedding, travel, retirement, debt, custom).
  - Each goal shows progress, what's left, the monthly need, the expected finish and whether it's on track, all
    worked out on the server (`core/decision/goals.py`, ported from v1).
  - Every figure shows its source. Limits are in `config/rules/goals.yaml`.
- **From chat:** "I want to save 10 lakh for a car by December 2028" shows a draft with the monthly need. "Create
  this goal" opens the filled-in form, and "show my goals" summarises them.
- **Home** shows your top two goals. Goals are included in data export and account deletion (migration 0008), and
  the Rahul demo has two goals.

## M9: Ask Saathi, for any money worry

Money SOS was hospital-only in v2. It now opens **Ask Saathi**, a chat that accepts any money worry, like v1's
assistant. See `docs/V1_TO_V2_PARITY.md` for the v1 feature map and the plan.

### Added (API)
- **Endpoints:** `POST /assistant/messages`, `GET /assistant/conversations`, `GET /assistant/conversations/{id}`,
  `PATCH /assistant/conversations/{id}` and `DELETE /assistant/conversations/{id}`.
- **14 intents**, matched deterministically by keyword in English, Hinglish, Hindi and Marathi
  (`config/rules/intents.yaml`): hospital, scam, refund, appeal, cashless, emi, cashflow, readiness, afford, goal,
  protection, specialist, greeting, general.
- **Amounts** are parsed without an LLM (`core/assistant/amounts.py`): ₹, commas, k, lakh, crore and Devanagari
  digits. Each one is stored as a fact with its source.
- **EMI and cash-flow answers** come from the existing forecast, and only with an active consent. Without one,
  Saathi asks for consent.
- **Purchases and goals:** Saathi asks for the price or date. Working out whether the user can afford it is M11;
  creating the goal is M10.
- **General questions** go to the LLM. An answer containing any number the user didn't give is discarded and
  replaced by suggestions.
- **Replies** in English, Hindi and Marathi (`config/assistant/replies.yaml`), checked at startup.
- **Conversations** and their messages are stored encrypted (migration 0007). They're included in data export and
  account deletion.
- **`SAATHI_HELPLINE`** for the Human Saathi number.

### Added (apps)
- **Mobile:** `/assistant` (chat, voice, quick replies, cards, the sources of every number, history with rename and
  delete). Money SOS on Home opens it. A hospital worry leads to the hospital SOS with the text filled in. The
  home-screen widget still opens the hospital SOS listening.
- **Website:** `/app/assistant` with the same features. Every Money SOS button and the search palette open it, and
  `/app/sos?text=` prefills the hospital SOS.

### Tests
Python 695 (219 new), mobile 119 (22 new), website 90 (12 new). The chat was also checked in a browser against the
real API with the Rahul demo.

### Known
- **Hidden buttons:** "Can I afford it?" and goals buttons stay hidden until M10 and M11. Until then, the purchase
  reply mentions a screen that isn't there yet.

## FinSaathi: ready for Google Play

The mobile app and the 2.0 website are now **FinSaathi**. The in-app assistant keeps the name Saathi.

### Changed
- **Identity:**
  - Android app ID and namespace `in.finsaathi.app` (Kotlin sources moved; platform channel names follow);
  - iOS bundle ID `in.finsaathi.app`;
  - app name FinSaathi / फिनसाथी;
  - logo wordmark "FinSaathi" with no tagline;
  - website titles, Open Graph tags and `og.png`;
  - "Log in to FinSaathi";
  - "FinSaathi is locked", and the two other strings that name the app.
- **"Paytm" removed** from both apps' identity. Text that claimed a Paytm integration is now neutral ("UPI payments",
  "with your payment app"). The website's hackathon award badge still names the event. The v1 app in `apps/web` is
  unchanged.
- **Launcher icon:** an adaptive icon (cyan, shield-check mark, themed-icon layer) with PNGs for older Android.
  `apps/mobile/store/render_art.py` draws those and the Play Store icon and feature graphic.
- **Release signing** from `android/key.properties` (template: `key.properties.example`). `flutter build appbundle`
  refuses to build without it. `make mobile-aab` builds the Play bundle and checks for an https API and certificate
  pins.
- **The manifest drops geolocator's unused background-location service.** The app reads one position in the
  foreground only.

### Added
- **Delete my account** in the mobile app (More), which Google Play requires: a code to the phone, then `DELETE /me`.
  Then the phone's encrypted vault is wiped (files and key) and the app signs out. The deletion strings moved from
  the website into the shared ARB files.
- `apps/mobile/store/README.md`:
  - store listing text;
  - data safety answers;
  - permissions table;
  - declarations;
  - release steps.

### Verified
- `flutter build apk --release` succeeds. The APK is `in.finsaathi.app`, version 2.0.0 (1), target SDK 36, label
  FinSaathi / फिनसाथी. This settles the Gradle `TODO(verify)` from mobile onboarding.
- Tests: mobile 97 (2 new for account deletion), website 78.

## Design QA: references, Lighthouse and accessibility

Every page was compared with the HTML references, `/` and `/login` were run through Lighthouse, and the website was
checked with the keyboard, reduced motion, 200% zoom, dark mode and Marathi at 360px.

### Lighthouse (mobile, production build)

| Page | Performance | Accessibility | Best practices | SEO | LCP |
|---|---|---|---|---|---|
| `/` before | 59 | 96 | 96 | 92 | 7.5 s |
| `/` after | 94 | 100 | 100 | 92 | 2.6 s |
| `/login` before | 74 | 100 | 96 | 63 | 6.6 s |
| `/login` after | 93 | 100 | 100 | 63 | 2.8 s |

SEO on `/` needs `VITE_SITE_URL` for the canonical link, which production sets. `/login` is kept out of search on
purpose.

### Changed (website)
- **Fonts:** self-hosted subsets of the mobile app's variable fonts (`scripts/subset_fonts.py`) replace the full
  fontsource files. English pages now load about 108 kB of fonts instead of about 1.05 MB, and the Devanagari font
  loads only for Hindi or Marathi text.
- **`/login` is prerendered** like `/`, using `react-dom/static` so lazy pages render too. nginx serves `<path>.html`
  when it exists.
- **No 401 for first-time visitors:** the API sets a readable `saathi_session=1` hint next to the refresh cookie, and
  the site only tries `/auth/refresh` when the hint is there.
- **Case page** rebuilt to `web/case`: timeline, plan and sources side by side above 1200px, approve in the header,
  and the ledger's superscripts linked to numbered sources. "Why this?" starts closed, and the no-commission note
  sits under the options.
- **Sources** stack inside narrow columns. They use a container query, not a viewport breakpoint.
- **Contrast:** the story phone cards on the landing page, the ghost buttons on Login and Home, and the cash-flow
  chart labels, which now have a white halo.
- **Logo link** reads "Saathi by Paytm (Home)", so its accessible name starts with the visible text.
- **Keyboard:** the first Tab on a signed-in page reaches "Skip to content". Before this, focus jumped into the
  content on first load.
- **Reduced motion** also stops looping animations after one cycle.
- **Ledger amounts** never wrap, so the "−" stays with its amount when labels are long (Marathi at 360px).
- `npm run serve:dist` serves the production build locally the way nginx does.

### Changed (mobile)
- The theme's default font is Inter, and Anek Latin for display and headline styles, with Anek Devanagari as the
  fallback. Screens that use the theme's text styles were falling back to the platform font.

### Not changed
- The v1 mobile screens (home, SOS, plan, case timeline, alerts, consents, family, money back) keep their v1 layout.
  Matching the 2.0 references means rebuilding each one with the design-system widgets.

## Mobile: onboarding

The first-run screens in `apps/mobile` are rebuilt from design system §8 (`mobile/welcome`, `mobile/language`, the
phone number, `mobile/otp`, `mobile/link-accounts`, `mobile/all-set`).

### Added (mobile)
- **Welcome** (night): the logo, the SOS orb, "Life happened? Tell Saathi.", then "Get started" and "I already have
  an account".
- **Progress dashes** over four steps:
  1. **Language:** native script first, English name second. The screens switch language as soon as one is chosen.
  2. **Phone number, then the code.**
     - The code step has "Change", the six boxes and the resend countdown from the API.
     - It shows the safety note, and in a demo build the demo code.
     - Errors: a wrong code turns the boxes red; the lockout says how long to wait and disables the step until it
       lifts; expired and unknown codes offer a new code.
     - New users then add their name and city.
  3. **Link accounts:** three reassurances, then "Link accounts", which opens the Account Aggregator's consent page
     (`cashflow_alerts`). If it's closed without approving, the step stays and says so. "Skip for now" moves on.
  4. **All set:** a green check and "You're all set, {name}". With linked accounts it shows the first readiness score
     and the top fix; otherwise it says the score comes after linking. There's a fingerprint-lock switch and "Go to
     home".
- **Reading the code from the SMS** on Android with Google Play services' SMS User Consent API (the user approves
  that one message; no SMS permission). Elsewhere the keyboard's one-time-code suggestion fills the boxes.
- The mobile client reads `retry_after`, `attempts_left` and `resend_after_seconds` from the sign-in API.
- Strings in English, Hindi and Marathi.
- 10 new tests:
  - the whole first run in Marathi, with the code read from an SMS;
  - Money SOS after skipping the link step;
  - the Account Aggregator flow, approved and not approved;
  - a returning user going straight to Home;
  - the resend countdown;
  - a wrong code and the lockout;
  - "I already have an account";
  - SMS code extraction;
  - the client parsing sign-in errors.

### Changed (API)
- **Money SOS works without a linked bank account** (§8). When there's no Account Aggregator consent for Money SOS:
  - the planner doesn't fetch bank data; the gateway refuses the read and the refusal is audited;
  - pay now is ₹0, recorded with its reason by `core.decision.money_sos.pay_now_unlinked`, so the plan covers
    everything after the cashless approval;
  - the case timeline says no bank account is linked;
  - the loans' affordability check is marked "not checked" and doesn't block the option.

  This replaces the earlier 409 `consent_required`. Purpose limitation still holds: a consent given for another
  purpose isn't used either.
- Both apps show a non-blocking guardrail as an amber "not checked" instead of a red failure.

### Not verified here
- The Android build. Gradle couldn't be downloaded (HTTP 504), so the Kotlin SMS consent code and the
  `play-services-auth-api-phone` dependency are marked `TODO(verify)`.

## Website: the signed-in shell and home

The web app shell is rebuilt from `web/shell-first-run` and design system §9. Home now has a first-run state and
the v1 dashboard (`web/dashboard`).

### Added (website)
- **Sidebar** (248px, night): Money SOS, Home, Cases, Alerts with the unread count, Family, Money back, the Account
  group (Data and consents, Settings, Help), and the user block.
  - At 1200px and below it becomes a 72px icon rail with tooltips.
  - At 768px and below it becomes a bottom tab bar (Home, Alerts, Family, Money back) with a floating SOS button.
- **Top bar** (68px):
  - the breadcrumb, with the case title on case pages;
  - search ("Search or jump to…", or Ctrl K / ⌘ K) over pages, recent cases and actions, including "Start Money SOS"
    and "Report a scam";
  - the acting-for switcher and the language menu;
  - the bell, which opens a right-side drawer of alerts;
  - the profile menu: name and masked phone, Settings, Data and consents, Language, Help and support, and Log out.
- **Acting for** a Family Circle member:
  - Money SOS and new appeals start with that person selected;
  - Cases shows only their cases;
  - a night bar runs across the app with "Switch back to you";
  - case pages show a night "Acting for Baba" pill.
- **Idle sign-out** after 15 minutes with no activity in any open tab. The app shows "You've been signed out to keep
  your account safe" with "Log in again", and it also checks when a tab comes back into view.
- **First-run home:** "Welcome to Saathi, {name}", the setup checklist (verify number, link accounts, add family),
  the readiness empty state, and the "Money SOS works right away" banner. Setup can be hidden.
- **Returning home**, the v1 dashboard:
  - readiness with the top fixes;
  - the live case: covered, paid now and plan;
  - money back;
  - "Needs your attention";
  - a 14-day cash-flow chart, with its sources and a table for screen readers;
  - family, data sharing and recent activity.
- **Help and support** (`/app/help`): the helpline, the Grievance Officer, Scam SOS, cashless hospitals, the vault,
  consents and privacy.
- Every new string in English, Hindi and Marathi.
- 11 tests: the sidebar, search, acting for, the notifications drawer, the profile menu and log out, idle sign-out
  (including activity in another tab), Help, first run, hiding setup, and the dashboard.

### Added (API)
- `GET /cashflow`: the EMI predictor's day-by-day 14-day balance for each account with an EMI.
  - It shows the expected balance before each day's EMIs, the EMIs and credits on each day, and the facts behind the
    numbers.
  - It uses only data shared under a consent for the EMI predictor.
  - It's computed by `project_balances` in `core/signals/cashflow_forecast.py`. That function shares its flow
    calculation with the EMI alert, so the chart's EMI-day balance matches the alert's figure (tested).

### Changed
- The family helpers (`ownerLabel`, `canActFor`) moved from the SOS page to `src/lib/family.ts`.
- `SetupChecklist` puts its button under the task at 560px and below.
- `TopBar` shows a search icon at 768px and below.
- New `SideDrawer` design-system component.

### Not built yet
- Viewing a family member's own alerts or readiness. That needs a scope-checked read API; for now the acting-for
  switch covers cases, Money SOS and appeals.
- The "Money back" panel lists each recovery with its amount but shows no total: a total would be new money maths
  outside `core/` (AGENTS rule 1).
- The sidebar's user block shows the city instead of a plan, because there is no plan or subscription data.

## Website: log in

`/login` in `apps/website` is rebuilt from `web/login` and `web/otp` in
`docs/Design/saathi-auth-and-onboarding.html`, with `PhoneField` and `OtpInput`, on the existing OTP API.

### Added (website)
- The split screen: a night panel with "Welcome back." and three promises, and a 420px form. Below 900px the panel is
  a 200px header and the form fills the screen.
- The phone step and the code step:
  - "Change number";
  - six boxes that send the code on the sixth digit;
  - a "Resend code in 0:24" countdown;
  - the safety note.
- §8 errors:
  - a wrong code turns the boxes red with "That code didn't match. Check the SMS and try again.";
  - after five wrong codes, "Too many attempts. Try again in 10 minutes." and the code step is disabled;
  - expired and unknown codes offer a new one straight away;
  - an invalid number, being offline, or asking for too many codes each get their own message.
- §8 redirects:
  - new users add a name and city, then start on `/app`;
  - returning users go back to `?next=` (only `/app` paths are accepted), otherwise `/app`;
  - someone already signed in goes straight on.
- `/signin` now redirects to `/login`, and the session guard sends signed-out visitors to `/login?next=…`.
- The strings in English, Hindi and Marathi. The old sign-in page and its strings are removed.
- 13 tests: the steps, paste, wrong code, the lockout, a locked number, resend, a new user, the redirects, Hindi,
  and `?next=` safety.

### Changed (API)
- Sign-in errors now carry a code: `otp_wrong` (with `attempts_left`), `otp_locked` (429, with `retry_after` and
  `Retry-After`), `otp_expired`, `otp_missing` and `otp_unavailable`. The mobile client already reads this shape.
- The lockout:
  - The fifth wrong code in a row locks the number for 10 minutes.
  - Asking for a new code neither resets the count (wrong attempts carry over to the new code) nor lifts the lock.
  - Each lock is recorded in the audit log as `auth.sign_in_locked`.
- `POST /auth/otp/request` returns `resend_after_seconds`.
- New rules file `config/rules/auth.yaml`: the wrong-code limit, the lockout length and the resend wait.
- Tests for the error codes, the lockout and its expiry, attempts carrying over to a new code, and a right code
  resetting the count.

### Not built yet
- "Continue with Paytm" is hidden until Paytm log in is available.
- "Terms of use" links to the contact section until `/terms` exists.

## Website: the public landing page

`/` in `apps/website` is rebuilt from `docs/Design/saathi-landing.html`, on the design-system components.

### Added
- The §6 sections, in the reference's copy:
  - the hero with `HeroDemoPhone` and the trust strip;
  - the three-chapter problem, the `ScrollStory` of four screens (readiness, EMI warning, plan, money back) and the
    `ProofLedger` with its sources;
  - Family Circle, the consent switches, for business and the FAQ;
  - the final call to action and the footer.
- `SiteHeader` and `MobileMenu`, with links to the sections, and a footer language switch.
- §7 motion: a staggered hero entrance and the demo loop. The scroll story dims steps outside the middle band. Under
  reduced motion everything is still and the demo shows its finished plan.
- §7 breakpoints:
  - ≤1080px: tighter navigation and story columns.
  - ≤900px: one column, the menu button, two-column trust strip and business grid, shorter sections, and each story
    step shows its own screen inline. This switch is CSS only.
  - ≤560px: one-column trust strip and business grid, a smaller proof ledger and FAQ questions.
- Every new string in Hindi and Marathi.
- `/login` now leads to sign-in, keeping `?next=`.
- Prerendering: `/` is HTML at build time and hydrates in the browser, so it reads fully with JavaScript off. Every
  other path gets an empty shell, `app.html`.
- Metadata:
  - the reference title and description, Open Graph and Twitter cards, and a canonical URL;
  - `og.png`, rendered from `og/og-image.html` by `npm run og-image`;
  - `robots.txt`, plus `sitemap.xml` when `VITE_SITE_URL` is set.
- Tests: the landing sections and navigation, FAQ disclosures, switching to Hindi, and hydration of the prerendered
  HTML without a mismatch.

### Changed
- The landing page's JavaScript is about 45 kB gzipped beyond React, React DOM and React Router (budget: 60 kB).
  Hindi and Marathi strings load only when chosen, and every page except `/` loads on first visit.
- nginx serves `index.html` only for `/` and `app.html` for every other path. The CI smoke test checks both, and
  `og.png`.
- `MobileMenu` opens with focus on Close (a `data-autofocus` hint to the focus trap).
- The old landing page's strings were removed (70 keys in each language).
- Anchor links land below the fixed header.

### Not built yet
- `/terms`, `/consent-policy`, `/grievance` and `/business`. Their footer links go to the footer's contact section.
- The store buttons point to `#get` until `VITE_SAATHI_ANDROID_URL` and `VITE_SAATHI_IOS_URL` are set.

## Design system v2: tokens and components

This adds `docs/Design/SAATHI_DESIGN_SYSTEM.md` §2–§4 and §10 to the website (`apps/website`) and the app
(`apps/mobile`). No screens were rebuilt; they adopt the components in the next steps.

### Added (website, `apps/website/src/ds/`)
- Tokens (`tokens.css`):
  - the §2 palette, including on-night text and the website's dark-mode surfaces (`.site-theme`);
  - Anek Latin and Anek Devanagari (self-hosted, with the width axis) as the display face, with Inter for UI;
  - the website and app type scales, with +10% line height in Hindi and Marathi;
  - radius hierarchy, the three permitted shadows, breakpoints at ≤560, ≤768, ≤900, ≤1080 and ≤1200, and motion
    easings;
  - the display font is preloaded in production builds.
- v1 components:
  - SosControl, ListeningOrb, ActingForSwitch (and its night pill);
  - Ledger (staggered reveal and a one-time count-up), SourceNote, OptionCard, ClauseExcerpt;
  - AlertRow, ReadinessRing (with a first-run "—"), Timeline and TimelineStep, ConsentRow (with Toggle),
    FamilyMemberCard, MoneyBackItem;
  - Buttons, StatusPill, Panel, IconTile, Avatar, logo;
  - TabBar (with the floating SOS), Sidebar (with the 72px rail), ChatMessage.
- v2 components:
  - SiteHeader, MobileMenu (focus trap, Esc, scroll lock);
  - HeroDemoPhone (the §7 loop, the finished plan under reduced motion, a polite transcript);
  - TrustStrip, ChapterCard and FactCard, ScrollStory (middle-band observer, inline screens at ≤900px);
  - ProofLedger (linked markers and source cards), FAQ, LanguageToggle;
  - PhoneField, OtpInput (auto-advance, backspace, paste and SMS autofill);
  - TopBar, CommandPalette (Ctrl/⌘ K, grouped results, keyboard), ProfileMenu (ARIA menu), SetupChecklist,
    ProgressDashes.
- Their own strings in English, Hindi and Marathi; 21 tests; a dev-only gallery at `/design`.

### Added (app, `apps/mobile/lib/ds/` and `lib/theme/tokens.dart`)
- Tokens:
  - the §2 palette and on-night colours;
  - radius hierarchy, spacing and icon size;
  - motion (`SaathiMotion`, which honours reduced motion);
  - `SaathiType` with bundled variable Anek Latin, Anek Devanagari and Inter: the width axis, tabular figures,
    +10% line height in Hindi and Marathi. Fonts are under the OFL, and their licences are registered.
- Components:
  - SosControl (hold or tap), ListeningOrb, ActingForSwitch;
  - Ledger, SourceNote, OptionCard, ClauseExcerpt;
  - AlertRow, ReadinessRing, TimelineStep, ConsentRow, FamilyMemberCard, MoneyBackItem;
  - SaathiButton, StatusPill, Panel, IconTile, SaathiAvatar, SaathiToggle, SaathiTabBar;
  - ProgressDashes, PhoneField, OtpInput (one real field behind the boxes, so the keyboard's SMS code suggestion,
    paste and Backspace work).
- Lucide icons at the spec's 1.8 stroke (`SaathiIcon`, via `flutter_svg`). 17 widget tests.

### Changed
- Token values that now follow the spec on existing screens:
  - `red` #E5484D (was #D93A3F on both platforms);
  - on the web, `cyan-ink` #0070C0, `amber-ink` #8A5300, `green-ink` #0B6E37, `red-ink` #B4232A;
  - the web focus ring is 3px cyan;
  - Hindi and Marathi text on the web uses Anek Devanagari (Noto Sans Devanagari is removed).
- Web: the Hindi and Marathi line-height rule now sits on the root element only. Before, it reset every nested
  element to 1.65, which spread out multi-line headings.
- Mobile: `SaathiRadius.button` is 16, per the spec (it was 28 and unused).

## 2.0 website

`apps/website` is the new 2.0 website on the 2.0 API. `apps/web` stays the v1 app; v1 is unchanged.

### Added
- Public site:
  - landing page (promise, an example plan, features, how it works, trust rules and an FAQ);
  - plain-language privacy page;
  - sign-in by phone code, with a profile step for new users.
- Signed-in web app with the same journeys as the mobile app:
  - Home: readiness, alerts, cases and money owed;
  - Money SOS: who it is for, typed or recorded voice, a photo of the estimate, and progress steps;
  - case page:
    - live plan with every figure's source;
    - "Why this?" with score bars and the no-commission note;
    - feasible and infeasible options;
    - an approval dialog listing each step;
    - pre-authorisation status, evidence and a live timeline;
  - alerts with evidence and suggestions;
  - Family Circle: scopes, accept with code, and requests to join;
  - consent dashboard: turn on through the AA in a new tab, turn off with deletion;
  - Recover: appeals with numbered sources and the escalation ladder, money owed with dispute;
  - emergency vault: drag-and-drop, share and preview;
  - cashless hospitals, with the location rounded to about 100 m;
  - Scam SOS with honest results, the 1930 report and the bank complaint;
  - settings, data export, account deletion and demo tools.
- English, Hindi and Marathi. The mobile ARB files are the shared base, and tests check that every key and
  placeholder is translated.
- Accessibility and responsiveness:
  - skip links, labelled controls, focus rings, live regions and reduced motion;
  - native modal dialogs;
  - a phone layout with a bottom SOS button.
- Production image `apps/website/Dockerfile`: nginx running as non-root, strict CSP, a same-origin `/api` proxy
  with WebSockets, and immutable asset caching. Also a compose `website` service on :8300, a CI job (typecheck,
  tests, build) and an image smoke test.
- 27 Vitest tests: formatting, the dictionaries, the auth client, and the main screens against the mobile app's
  captured API fixtures.

### Changed (2.0 API, for the website)
- Website session mode: with `X-Saathi-Client: web`, the refresh token goes into an HttpOnly, SameSite=Strict cookie
  instead of the response body. Refresh and logout read that cookie only together with the header. Apps are
  unchanged.
- `WS /ws/cases/{id}` accepts the access token as the subprotocol pair `saathi.bearer, <token>`, because browsers
  cannot set headers on a WebSocket.
- `POST /aa/consents` takes an optional `return_to`, which must be on `SAATHI_WEB_ORIGINS` (no open redirects). The
  mock AA links back to it.
- Tests for all three are in `tests/integration/test_web_client.py`.

## M8: Security, evals, observability, CI, production image, demo

v1 is unchanged (109/109). The Python suite has 457 tests and the Flutter app 70; ruff, `mypy --strict` and
`flutter analyze` are clean. `make demo` plays the whole §13 demo offline in about 1.5 s, and every figure
matches. Presenter time is 5:10 for the core scenes, or 5:50 with the optional Scam SOS.

### Added
- Privacy and security (§11):
  - `GET /me/export` (all of a user's data) and account deletion via `POST /me/delete/code` and `DELETE /me`.
    Deletion revokes consents and deletes their data, the user's vault files and cases, and keeps an audit entry.
  - Purpose limitation: the gateway accepts a consent only if its template's `used_by` includes the calling
    playbook's purpose. Playbooks can declare `consent_purposes`, and signals read only accounts consented for
    their purpose.
  - Rate limits in `config/rules/rate_limits.yaml`: OTP requests per phone and per IP, OTP checks per IP, and
    API calls per user. Over the limit returns 429 with `Retry-After`.
  - Request-context middleware: an `X-Request-ID` on every response, security headers (HSTS in production) and
    `no-store` caching. API docs are off in production.
- LLM (§12):
  - `integrations/llm/router.py`: a per-task fallback chain, caching of identical extraction calls and a token
    budget per case, all set in `config/llm.yaml`.
  - `integrations/llm/openai_compat.py`: an adapter for any OpenAI-compatible endpoint (`SAATHI_OPENAI_API_KEY`);
    without a key, every task uses the mock.
  - `integrations/llm/guard.py`: replaces personal details with tokens before a call and restores them after.
    Instructions found in letters are masked (`core/security/injection.py`). Extraction asks only for quotes;
    Saathi finds their positions in the letter itself.
- Golden evals: `tests/golden/test_family_sos.py`, covering the exact plan, every ₹ traced, and Rahul's honest
  "No current hospital admission was found for you.", plus `test_emi_alert.py`. `tests/golden/checks.py` now
  reads shorthand amounts such as ₹30K and ₹1.3 lakh, so they are traced too.
- Unit tests: `tests/unit/test_llm_safety.py` and `tests/unit/test_observability.py`. They check that no
  personal data reaches a provider, that spans round-trip, that the injection eval passes, and cover fallback,
  cache, budget, the OpenAI adapter over a mocked transport, log redaction, Sentry scrubbing and gateway span
  attributes.
- Observability:
  - JSON logs with request and trace IDs and personal data redacted (`core/observability/logging.py`).
  - OpenTelemetry over OTLP/HTTP for FastAPI, SQLAlchemy and `gateway.invoke` spans
    (`core/observability/tracing.py`).
  - Sentry with `before_send` scrubbing (`core/observability/errors.py`).
  - All three are off unless configured.
- CI (`.github/workflows/ci.yml`):
  - v1 Node checks;
  - Python ruff, format check, mypy, pytest and the offline demo;
  - migrations on Postgres with pgvector: upgrade, `alembic check`, downgrade, upgrade;
  - Flutter format, analyze and tests, and an obfuscated release APK artifact with its symbols;
  - the production Docker image build, with a smoke test of health, seeding and the non-root user.
- Production image for the 2.0 API:
  - multi-stage, non-root, with a health check;
  - an entrypoint with optional migrate-on-start and proxy headers trusted only from `FORWARDED_ALLOW_IPS`;
  - copies every runtime directory (the old image was missing `integrations`, `mcp_servers`, `config`,
    `playbooks` and `data/samples`).
- Demo: `docs/DEMO_SCRIPT.md` and `scripts/demo_run.py`, run with `make demo`. `tests/e2e/test_demo_run.py`
  runs the same demo in CI with every non-loopback connection refused and asserts the six-minute limit.

### Changed
- The Money SOS records "₹1.3 lakh less borrowed than a full loan" as a computed `less_borrowed` fact
  (`estimate - gap`). The new golden test found this figure on screen without evidence.
- The 2.0 API reads `SAATHI_OPENAI_API_KEY` and `SAATHI_OPENAI_BASE_URL`, not v1's `OPENAI_API_KEY`, so a v1 key
  in `.env` never sends 2.0 data to a hosted model. `LLM_PROVIDER` is gone.
- The `cashflow_alerts` consent purpose now names every use, including the Money SOS pay-now check, and lists
  `money_sos` in `used_by`.
- `pyproject.toml` declares the OpenTelemetry and Sentry packages. The compose `saathi-api` service runs the
  production image in dev mode with one worker and a volume for encrypted files.

### TODO(verify)
- `config/llm.yaml`: the `gpt-4o-mini` model name against the provider's current model list.
- `integrations/llm/openai_compat.py`: JSON mode (`response_format`) and the usage fields on the target
  endpoint.

## M7: Fraud shield, cashless navigator, emergency vault, bill shock

v1 is unchanged (109/109). The Python suite has 426 tests and the Flutter app 70; ruff, `mypy --strict` and
`flutter analyze` are clean, and the Android debug APK builds. Fixture outcomes:
- 2 Dec: "Credit card bill of ₹38,000 is 1.6× your usual ₹24,000".
- 26 Dec, 1:30 AM: three UPI payments totalling ₹24,997 to a new handle and a ₹15,000 KYC collect request are
  flagged. Scam SOS blocks the Demo Savings Bank account (the bank confirms with references) and reports the
  Demo Salary Bank account as NOT blocked, with steps.

### Added
- Fraud shield and Scam SOS (§6.6):
  - detector: `core/signals/fraud.py` (rules in `config/rules/fraud.yaml`, with the 1930 helpline and
    cybercrime.gov.in sourced from I4C/MHA);
  - orchestration: `core/orchestrator/scam_sos.py`;
  - API: `GET /fraud/suspicious`, `POST /fraud/sos`, `GET /fraud/sos/{case_id}`;
  - fraud alerts in the daily job, the `fraud_sos` playbook, and a mock `bank_controls` partner.
- Scam SOS is honest: a channel is "blocked" only with the bank's own reference. A unit test covers every other
  answer, and a golden test runs with no partner API.
- Report and dispute: the 1930/cybercrime.gov.in report summary and the bank dispute letter are built only from
  case facts, and the letter's figures are checked by `check_draft`.
- Bill shock (§6.7): `core/signals/bill_shock.py` and `config/rules/bill_shock.yaml`. A bill at 1.5× or more of
  the payee's 3-bill median and ₹1,000 or more above it, plus new subscriptions, with split-payment and autopay
  suggestions.
- Cashless navigator (§6.10):
  - API: `GET /policies`, `GET /hospitals/network` and `GET /cases/{id}/preauth`;
  - mock tools: `provider.search_network_hospitals` (scope `view_policy`) and `provider.get_preauth_status`
    (scope `track_case`);
  - synthetic hospitals in `data/fixtures/rahul/network_hospitals.json`;
  - the city-centre fallback in `config/benchmarks/city_centroids.yaml`;
  - search points rounded to about 100 m.
- The gateway takes `acting_for_user_id` for calls without a case, so a hospital search on Baba's policy is
  still scope-checked there.
- Emergency vault (§6.4):
  - code and API: `core/vault/service.py` and `/vault/documents` (upload, list, content, delete, share,
    unshare);
  - migration `0006`: document title (encrypted), type, size, SHA-256, and `vault_shares`;
  - rules: only owners share; a share lapses when the member leaves the circle; members who upload for the owner
    keep an automatic share;
  - case photos now go through the vault;
  - the seed writes a synthetic one-page PDF for Baba's policy schedule.
- App:
  - new screens: Scam SOS (list, one-tap block and report, honest result, call 1930, copy the report and
    complaint), Cashless hospitals (approximate location via `geolocator`, city fallback);
  - changed screens: a server-backed vault with encrypted offline copies and sharing, a pre-authorisation card
    on hospital case timelines, Home quick actions, and a "26 Dec, 1:30 AM" demo moment;
  - strings in English, Hindi and Marathi.

### Changed
- Fixture: Rahul's November card bill is ₹38,000 (was ₹31,000), the Diwali bill behind the December crunch.
  Readiness 62, the ₹4,400 EMI shortfall and the SOS figures are unchanged.
- Fixture: new `later` entries for the pre-authorisation stages, the scam, and the banks with a blocking API.
- On 2 Dec the signals job raises 4 alerts (the bill shock is new).

### Not done yet
- In-app PDF preview (PDFs are saved offline but not rendered).
- Real bank blocking APIs and a partner source for pending UPI collect requests (both mock-only, `TODO(verify)`).
- Push notifications for fraud alerts (the alerts list and the daily job carry them).

## M6: Flutter app

v1 is unchanged (109/109 Node tests). The Python suite has 380 tests; ruff and `mypy --strict` are clean. The
Flutter app has 60 tests; `flutter analyze` is clean. With the fixtures, the SOS screen shows cover ₹1,10,000, pay
now ₹20,000 and gap ₹30,000 for Baba, and approving asks for biometrics before anything is sent.

### Added
- `apps/mobile` (spec §10), Flutter 3.47 with Riverpod, go_router and dio. Screens:
  - onboarding: language, phone OTP, profile, AA link, Family Circle;
  - Home: readiness, hold-to-speak Money SOS, alerts;
  - SOS: voice, text or photo, who it is for, analysis steps, the plan with evidence on every figure, options
    and biometric approval;
  - alerts, the consent dashboard with an AA WebView, Family Circle, Recover (appeals and money owed), the
    encrypted offline vault, the live case timeline and settings.
- Strings in English, Hindi and Marathi; design tokens from the spec; Indian rupee grouping without floating
  point.
- Hand-written typed API client (`lib/api`) with token refresh and certificate pinning. Its models and widget
  tests read real API responses captured by `apps/mobile/tool/export_fixtures.py`.
- Android: a home-screen Money SOS widget that opens SOS with the microphone on, `FLAG_SECURE` on sensitive
  screens, cloud backup off, and cleartext allowed only in debug builds for the emulator host.
- API for the app:
  - phone OTP sign-in (`/auth/otp/request`, `/auth/otp/verify`, `/auth/refresh`, `/auth/logout`) with
    15-minute JWTs and rotating refresh tokens (migration `0005`, `auth_sessions`);
  - `GET/PATCH /me`;
  - `POST /speech/transcribe` (`integrations/speech`, mock provider);
  - `POST /cases/{id}/documents` (encrypted file store in `core/storage`);
  - `WS /ws/cases/{id}`.
- `make mobile-get`, `mobile-run`, `test-mobile`, `mobile-fixtures` and `mobile-apk`, and a Flutter job in CI.

### Changed
- `current_user` accepts `Authorization: Bearer`. The `X-Saathi-User` header still works outside production
  for tests and dev tools; production ignores it.

### Not done yet
- Push notifications (`firebase_messaging` needs a Firebase project), the iOS widget, and a server-side vault
  (M7).
- `POST /cases/{id}/voice` for adding a voice note to an open case; voice SOS goes through
  `/speech/transcribe` and the user confirms the text.
- OTP request rate limiting (M8) and an SMS sender for production codes.

## M5: Claim appeals and money owed

v1 is unchanged (109/109 Node tests). The Python suite has 358 tests; ruff and `mypy --strict` are clean. From
the sample settlement letter Saathi reads a ₹18,000 deduction under clause 4.2, finds the ground "room upgrade not
by choice" from the hospital record, and drafts an appeal that cites both. The ₹20,000 failed UPI payment of 9 Dec
has a T+5 deadline of 14 Dec and is owed ₹100 compensation per day after that.

### Added
- Claim appeal assistant (§6.13): `core/recover/extraction.py` (each LLM-extracted field must quote the letter
  exactly), `grounds.py` (`config/rules/appeal_grounds.yaml`), `drafting.py` (every number needs an `[F<n>]`
  citation to a case fact whose value matches; a failing draft falls back to a deterministic template), and
  `appeals.py` (insurer, then IRDAI Bima Bharosa, then the Ombudsman; `config/rules/grievance.yaml`).
  `/appeals` API.
- `grievance` mock MCP server: `submit_insurer_grievance` (write: approval and idempotency key),
  `get_grievance_status`, `get_escalation_options`. Saathi only files with the insurer; for regulators it
  hands over the portal.
- `integrations/llm`: `LLMProvider` (`locate`, `draft`) with a deterministic `MockLLMProvider`.
- Money-owed tracker (§6.14): `config/rules/rbi_tat.yaml` (RBI/2019-20/67, calendar days) and
  `config/rules/money_owed.yaml`; `core/recover/money_owed.py` (deadline and compensation maths, refresh
  from Paytm orders, auto-resolve on reversal from Paytm or AA, dispute after the deadline); `/money-owed` API.
- Payments mock: `paytm.fetch_order_list`, `paytm.raise_dispute`. Provider mock: `provider.get_discharge_records`.
- Reminders (`core/recover/reminders.py`), run by the daily signals job: TAT due, overdue with compensation,
  dispute raised, appeal ready to review, appeal due for escalation.
- Playbooks `playbooks/v2/claim_appeal.yaml` and `failed_upi_refund.yaml`. Gateway audit records `initiated_by`
  (user or job).
- Migration `0004`: money-owed unique index, payee, case link and resolved date; appeal letter text
  (encrypted), citations, drafter and grievance reference.
- Golden tests (`tests/golden/`) for the fixture letter and the failed UPI payment: every rupee figure in the
  output traces to evidence.

### Not done yet
- Reading letters from images or PDFs (OCR), and real LLM adapters.
- Spotting failed payments from bank narrations alone (today they come from Paytm order history).

## M4: Family Circle and Money SOS

v1 is unchanged (109/109 Node tests; its playbook loader ignores `playbooks/v2/`). The Python suite has 307
tests; ruff and `mypy --strict` are clean. At 2:10 AM on 9 Dec the fixture produces: cashless ₹1,10,000, pay now
₹20,000, gap ₹30,000, recommended "Claim + ₹30K plan", "₹1.3 lakh less borrowed than a full loan", every figure a
case fact with its source.

### Added
- Family Circle (§6.3): `core/family/service.py` and `/family` API. The member asks to join; the owner accepts
  with a one-time code sent to their own phone (or read out on a call); scopes are stored with an expiry
  (`config/rules/family.yaml`); the owner changes or removes them and removal is immediate.
- `core/identity/otp.py`: HMAC-stored codes with expiry and an attempt limit that survives failed requests; fixed
  `123456` outside production; production refuses until an SMS sender exists.
- Tool gateway (`core/gateway/gateway.py`, `tools.py`, `registry.py`): allowlist per playbook, strict inputs,
  family scope via `acting_for_user_id` (tools declare whether they touch the owner's or the caller's own data),
  `move_owner_money` refused for members, AA consent of the data's owner, fresh approval + idempotency key for
  writes, audit with `on_behalf_of_user_id` on every call; denials survive the request's rollback.
- Mock partners in `mcp_servers/` (insurer, provider_tpa, lender, payments) and Saathi-internal AA tools.
- `core/decision`: loan maths, pay-now / gap / affordability (`config/rules/money_sos.yaml`,
  `affordability.yaml`), option scoring ported from v1 (`option_scoring.yaml`) whose input model rejects any
  field but cost, risk, time and effort.
- `core/orchestrator`: 2.0 playbook loader (`playbooks/v2/`) and the Money SOS journey; `/cases` API with plan,
  options, evidence and timeline; `POST /cases/{id}/approve`.
- Migration `0003`: `otp_challenges`, `users.pay_now_cap`. Gateway policy in `config/rules/gateway.yaml`.

### Not done yet
- Voice input for the SOS (§6.9 SpeechProvider) and the Key Fact Statement step before loan approval (§6.11).
- Mock partners are called in-process, not over MCP transport.

## M3: Signals engine

v1 is unchanged (109/109 Node tests). The Python suite has 250 tests; ruff and `mypy --strict` are clean.
The seeded Rahul scenario reproduces the spec: readiness 62 with fixes "add a health top-up" and "build 1 more
month of emergency fund"; on 2 Dec, "EMI on 5th may bounce — move ₹4,400 from savings?" (₹9,800 projected);
"Baba's policy: room-rent cap — consider a top-up" citing clause 4.2.

### Added
- `core/signals/readiness.py` (§6.1): five components with spec weights; emergency fund from essential spend over
  90 days; health cover as effective cover (sum insured x room-rent factor x (1 - co-pay)) against the city
  benchmark; debt load linear between 30% and 60%; family and hygiene checklists. Score rounded down; fixes
  ranked by estimated gain. Config: `config/rules/readiness.yaml`.
- `core/signals/coverage_gap.py` (§6.2): room-rent cap, co-pay, sub-limits, active waiting periods and low sum
  insured, each citing the matching clause. Config: `config/rules/coverage.yaml`,
  `config/benchmarks/city_hospital_costs.yaml`.
- `core/signals/cashflow_forecast.py` (§6.5): 14-day projection with salary on its latest likely date, recurring
  debits, median daily spend; multiple EMIs without double counting; move-funds / due-date-change / part-payment
  suggestions; evidence for every figure. Config: `config/rules/emi_predictor.yaml`.
- `core/signals/renewal_guard.py` (§6.8): 30/7/1-day reminders, grace-period warning, lapse.
  Config: `config/rules/renewal.yaml`.
- `core/signals/context.py` (read-only views; Family Circle policies need an unexpired `view_policy` scope),
  `core/signals/alerts.py` (one alert per condition, status kept across runs, stale unacted alerts removed),
  `core/signals/jobs.py` (daily job, also expires consents), `core/money.py` (Indian ₹ formatting).
- API: `GET /alerts`, `POST /alerts/{id}/act`, `POST /alerts/{id}/dismiss`, `GET /readiness`,
  `POST /readiness/recompute`, `POST /dev/signals/run`; `SignalsScheduler` started with the app.
- Migration `0002`: `alerts.dedupe_key` (unique per user) and `family_members.owner_alias`.

## M2: Account Aggregator

v1 is unchanged (109/109 Node tests). The Python suite has 163 tests; ruff and `mypy --strict` are clean.

### Added
- `integrations/aa/provider.py`: the `AAProvider` interface (spec §5.2) and provider-neutral consent, session,
  FI data and webhook models.
- `integrations/aa/mock.py`: `MockAAProvider` serving the Rahul/Baba fixture. Consents start PENDING; approval
  happens on a consent screen or after an optional delay; HMAC-signed webhooks shaped like Setu's
  (`CONSENT_STATUS_UPDATE`, `SESSION_STATUS_UPDATE`) are posted asynchronously or queued for tests.
- `integrations/aa/setu.py`: `SandboxAAProvider` for Setu's FIU APIs v2 (token auth with refresh, consents,
  revoke, data sessions, deposit parsing, shared-token and optional detached-JWS webhook verification), built
  from Setu's public docs with every unverified field marked `TODO(verify)`.
- `core/consent`: templates from `config/rules/aa_consents.yaml` (cashflow_alerts, emergency_once,
  family_policy, readiness_full) and the consent service. Webhooks only prompt Saathi to ask the provider for the
  consent's status; data is requested, fetched and stored only under a provider-confirmed ACTIVE consent; a
  fetch replaces earlier data; revoke, expiry and end of data life delete every row fetched under the consent,
  even when the provider call fails (audited).
- `core/signals/normalise.py`: rules-first categories (`config/rules/categories.yaml`, optional fallback hook
  recorded as `category_source`), counterparty keys (including UPI narrations), monthly recurring detection
  (`config/rules/recurring.yaml`: ±10% amount, ±3 days, at least 3, monthly gaps, frequent-payee filter) and
  EMI candidates (recurring NACH/ACH debits).
- API: `GET /aa/templates`, `POST|GET /aa/consents`, `POST /aa/consents/{id}/revoke`,
  `POST /aa/consents/revoke-all`, `POST /aa/webhooks`, and the dev-only mock consent screen `/mock-aa`.
  Callers identify with `X-Saathi-User` outside production until OTP sign-in exists.
- `core/rules.py` (rule files must carry `source` and `last_verified`), `core/durations.py`.

### Changed
- `/dev/seed/rahul` stores the fixture through the same ingest and normalisation path as a live fetch, so
  seeded transactions have rule-based categories and recurring flags.
- `core/fixtures/rahul_scenario.py` (moved from `services/saathi_api/seed/rahul_fixture.py`) is shared by the
  seed and the mock AA.
- Resolved M1 `TODO(verify)` items: purpose code 104 and the consent status names, both checked against
  Setu's docs (Setu's INITIATED is stored as PENDING).

## M1: Data model and fixtures

The 2.0 backend starts as a Python service next to v1 (decision recorded in `docs/V1_AUDIT.md` §10). v1 is
unchanged: 109/109 Node tests still pass. The new Python suite has 74 tests; ruff and `mypy --strict` are clean.

### Added
- `services/saathi_api`: FastAPI app with `GET /health` and dev-only `POST /dev/seed/rahul`,
  `POST|DELETE /dev/time-travel`, `GET /dev/clock`, `GET /dev/audit/verify`; `python -m saathi_api.seed` CLI;
  Dockerfile.
- `db/`: SQLAlchemy 2 models for all 22 tables in spec §4, and Alembic migration `0001` (pgvector extension,
  JSONB, arrays, `VECTOR(1536)` clause embeddings). Every table has `id`, `created_at`, `updated_at`; status
  values are CHECK constraints; `family_scopes` cannot store `move_owner_money`; rows fetched under an AA
  consent cascade-delete with it.
- `core/security/encryption.py`: AES-256-GCM envelope encryption with per-value data keys, key rotation via key
  ids, column-bound associated data, HMAC blind indexes; encrypted SQLAlchemy column types in `db/types.py`.
- `core/gateway/audit.py`: hash-chained append-only audit log with verification; database triggers block
  UPDATE, DELETE (and TRUNCATE on Postgres) on `audit_log`; tamper tests cover edits, re-hashing and deletion.
- `core/clock.py`: fixture clock (real, offset or frozen; IST-aware) used for every timestamp.
- `data/fixtures/rahul/scenario.json`: synthetic Rahul and Baba scenario (spec §13) with a deterministic
  expander; tests pin ₹11,000 closing balance, ₹400 median daily spend, ₹9,800 projected and ₹4,400 short on
  the 5th, and the later SOS, appeal and failed-payment numbers.
- `pyproject.toml`, `alembic.ini`, `infra/docker-compose.yml` service `saathi-api` (:8200), Makefile targets
  `install-py`, `api`, `migrate`, `test-py`, `lint-py`, `seed-local`; CI job for ruff, mypy and pytest.

### Changed
- `make test` runs both the v1 and 2.0 suites; `make seed` also seeds the Rahul scenario on the 2.0 API.
- `.env.example`: `SAATHI_ENV`, encryption and blind-index keys; `DATABASE_URL` is now opt-in (SQLite default).

## M0: Audit and restructure

No new product features. All 109 v1 tests pass; both projects typecheck; the web app and the Vercel bundle build.

### Added
- `docs/V1_AUDIT.md`: v1 code mapped to the 2.0 spec (exists / partial / missing), open decisions, and the planned
  home for each v1 module.
- `infra/docker-compose.yml`: API + web app, mock partner MCP servers (`mcp-mock`), PostgreSQL 16 with pgvector,
  Redis 7. The API reaches the mock partners over MCP Streamable HTTP via `MCP_URL_<SERVER>`.
- `infra/postgres/init/001_extensions.sql`: enables `vector` and `pgcrypto`.
- `services/api/src/mcpServers.ts` and `npm run mcp`: hosts the simulated partner MCP servers on their own.
- `Makefile`: `dev`, `dev-local`, `test`, `seed`, `seed-local`, `down`, `logs`, `mcp`, `typecheck`, `build`.
- `.env.example`: Postgres, Redis, port and MCP mock settings.
- Placeholder folders for the §2 layout: `apps/{mobile,console}`, `core/*`, `integrations/*`, `mcp_servers/*`,
  `config/{rules,benchmarks}`, `data/samples`, `db/migrations`, `tests/{unit,integration,golden,e2e}`.

### Changed
- `server/` moved to `services/api/` (package `@saathi/api`); `frontend/` moved to `apps/web/` (package `@saathi/web`).
- `data/playbooks/` moved to `playbooks/`; `data/*.json` fixtures moved to `data/fixtures/`.
- `docs/SAATHI_2.0_BUILD_SPEC.md` renamed to `docs/SAATHI_2.0_SPEC.md`, the name `AGENTS.md` refers to.
- `config.ts` exposes `FIXTURES_DIR` and `PLAYBOOKS_DIR`; the Vercel build ships `data/fixtures` and `playbooks`.
- Docker image keeps saved state in `/app/var` (was `/app/data`), so a volume never hides the bundled fixtures.

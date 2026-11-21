# Saathi 2.0 demo script: the Rahul scenario (spec §13)

Six minutes, fully offline, synthetic data only. Every figure below is checked by `make demo`
(`scripts/demo_run.py`) and by `tests/e2e/test_demo_run.py` in CI, so if the product changes a number the script
fails before the presenter does.

| Scene | Fixture time | Budget |
|---|---|---|
| 1. EMI alert (and the card bill shock) | Wed 2 Dec 2026, 7:30 PM | 0:40 |
| 2. Coverage gap on Baba's policy | same | 0:30 |
| 3. Rahul sets up Baba's Family Circle | same | 0:45 |
| 4. Family SOS for Baba | Wed 9 Dec, 2:10 AM | 0:55 |
| 5. Approve with biometrics | same | 0:30 |
| 6. +14 days: the appeal | Wed 23 Dec, 10:00 AM | 0:45 |
| 7. Money owed: the failed UPI payment | same | 0:30 |
| 8. Scam SOS (optional, skip if behind) | Sat 26 Dec, 1:30 AM | 0:40 |
| 9. Consent dashboard: revoke and delete | same | 0:35 |
| **Total** | | **5:10 core, 5:50 with scene 8** |

Scene 8 sits before the revoke on purpose: once Rahul revokes his bank-data consent, the fraud shield has nothing
to watch (purpose limitation, spec §11), which is the point of scene 9.

## Before the audience arrives (10 minutes)

1. **Check the whole demo offline.** Turn Wi-Fi off, then from the repo root:

   ```bash
   make demo            # or: .venv/Scripts/python scripts/demo_run.py   (Windows)
   ```

   It must end with `All figures match. Automated run: …s, offline.` Any other ending names the scene and figure
   that changed.

2. **Start the API with mocks only.** In `.env` (copied from `.env.example`) keep `AA_PROVIDER=mock`,
   `SPEECH_PROVIDER=mock`, and leave `SAATHI_OPENAI_API_KEY`, `OTEL_EXPORTER_OTLP_ENDPOINT` and `SENTRY_DSN` empty.
   Nothing then leaves the laptop. Set `SIGNALS_SCHEDULER_ENABLED=false` so the presenter controls when alerts
   appear, and `MOCK_AA_AUTO_APPROVE_SECONDS=2` if you will show a new consent.

   ```bash
   make migrate
   make api                        # 2.0 API on http://localhost:8200
   ```

3. **Seed without the Family Circle** (scene 3 sets it up live):

   ```bash
   curl -X POST "http://localhost:8200/dev/seed/rahul?family_circle=false"
   ```

   PowerShell: `Invoke-RestMethod -Method Post "http://localhost:8200/dev/seed/rahul?family_circle=false"`.
   Note the `users.rahul` and `users.baba` ids it prints for the fallbacks below.

4. **Two phones** (an emulator and a device, or two emulators) with the debug APK (`make mobile-apk` builds the
   release one; debug builds always show the demo tools). For an emulator, `adb reverse tcp:8200 tcp:8200` and
   build with `--dart-define=SAATHI_API_URL=http://localhost:8200`.
   - Phone A: sign in as **Rahul**, `+91 00000 00101`, code `123456`.
   - Phone B: sign in as **Baba**, `+91 00000 00102`, code `123456`.

   One phone is enough if you use the fallbacks for Baba's steps.

5. On Phone A open **More → Demo tools → Jump to 2 Dec, 7:30 PM** (this also runs the daily signals job).
   Copy `data/samples/settlement_letter_baba.txt` to the laptop clipboard (the emulator shares it) for scene 6.

## Scene 1: the EMI alert (0:40), Wed 2 Dec, 7:30 PM

**Phone A, Home.**

- Say: "It's the 2nd. Rahul's home-loan EMI of **₹14,200** goes out by NACH on the 5th. Saathi has projected
  his salary account from his own bank data, shared through the Account Aggregator, and the balance on the 5th
  will be **₹9,800**."
- Tap the alert **"EMI on 5th may bounce — move ₹4,400 from savings?"**. Point at the evidence: starting
  balance, daily spend, salary usually on the 7th, each with its source.
- Point at the second alert: **"Credit card bill of ₹38,000 is 1.6× your usual ₹24,000."**
- Readiness on Home shows **37/100** for now.

Key line: "Every rupee on this screen links to where it came from. No model did this arithmetic."

## Scene 2: coverage gap (0:30)

**Phone B (Baba), Alerts:** **"Your policy: room-rent cap — consider a top-up"**, clause **4.2**: room rent is
capped at 1% of the ₹3,00,000 sum insured (₹3,000/day).

- Say: "Baba is 72. His policy has a room-rent cap he has never heard of. Rahul can't see any of this yet, and
  he shouldn't be able to until Baba says so."

## Scene 3: Family Circle (0:45)

1. **Phone A:** **Family → Ask to join a family member's circle** → Baba's number `00000 00102`, relation *son*,
   name *Baba*.
   It asks for `view_policy`, `raise_claim` and `track_case`.
2. **Phone B:** **Family → My circle → Accept with code** → `123456`. The scopes are granted for 365 days.
   One-phone fallback:

   ```bash
   curl -X POST http://localhost:8200/family/invites/<invite_id>/accept \
     -H "X-Saathi-User: <baba id>" -H "Content-Type: application/json" -d '{"otp": "123456"}'
   ```

3. **Phone A:** **More → Run today's checks**, then Alerts: **"Baba's policy: room-rent cap — consider a top-up"**.
   Readiness goes **37 → 62/100**, with the two remaining fixes listed.

Key line: "Rahul can now help, but there is one thing no one can ever grant: moving Baba's money."

## Scene 4: Family SOS (0:55), Wed 9 Dec, 2:10 AM

**Phone A:** **More → Demo tools → Jump to 9 Dec, 2:10 AM**, then the red **Money SOS** button on Home.

- Under **Who is this for?** pick **Baba**, then hold to speak (the mock transcribes the fixture recording) or type
  *"Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."*
- The plan appears:
  - estimate **₹1,60,000** from the hospital,
  - cashless approved **₹1,10,000** by the insurer,
  - Rahul pays now **₹20,000** (his balance minus the next 14 days of bills and a safety buffer, capped by his
    own limit),
  - gap **₹30,000**.
- Recommended: **"Claim + ₹30K plan"**, **₹1.3 lakh less borrowed than a full loan**. Tap **Why this?** and
  **Where these numbers come from**: options are ranked only on cost, risk, time and effort; commission never
  affects the ranking.

## Scene 5: approve (0:30)

**Phone A:** **Approve this plan** with the fingerprint.

- Three actions go out, each with its own approval check and idempotency key: the cashless request
  (₹1,60,000), a **₹20,000** payment link to the hospital, and the **₹30,000** plan.
- **Phone B:** Baba's timeline shows **"Rahul (son) raised a hospital SOS for Baba"** and every step after it,
  live.

Key line: "Approving twice does nothing twice."

## Scene 6: the appeal (0:45), Wed 23 Dec

**Phone A:** **More → Demo tools → Jump to 23 Dec**, then **Recover → Appeals → Appeal a claim deduction**,
acting for Baba, paste the settlement letter and tap **Draft my appeal**. Fallback:

```bash
curl -X POST http://localhost:8200/appeals -H "X-Saathi-User: <rahul id>" -H "Content-Type: application/json" \
  -d "{\"letter_text\": $(python -c "import json;print(json.dumps(open('data/samples/settlement_letter_baba.txt').read()))"), \"acting_for_user_id\": \"<baba id>\"}"
```

- The final bill was ₹1,72,000; **₹18,000** was deducted "citing room category", clause **4.2**.
- The hospital's own record says the requested room was **unavailable on admission**, so the upgrade was not
  Baba's choice. That is the ground.
- The draft cites every number to a source. Before it is shown, any figure the model adds that is not in the
  case facts gets it thrown out and replaced by the template. Nothing is sent until Rahul approves.

## Scene 7: money owed (0:30)

**Phone A, Recover → Money owed.**

- The **₹20,000** UPI payment to the hospital on 9 Dec was debited but never confirmed. By RBI's turnaround
  rule it should have been back by **14 Dec**; from the 15th the bank owes **₹100/day**: **₹900** so far.
- **Raise dispute** files it with the compensation claim attached (after approval).

## Scene 8 (optional): Scam SOS (0:40), Sat 26 Dec, 1:30 AM

**Phone A:** **More → Demo tools → Jump to 26 Dec, 1:30 AM**, then the fraud alert.

- **3 payments totalling ₹24,997** to a new payee between 1:12 and 1:18 AM, plus a ₹15,000 "KYC update" collect
  request.
- **Scam SOS:** the savings bank's API confirms UPI and debit card blocked on XXXXXXXX7710. The salary bank
  has no such API, so Saathi says plainly **NOT blocked** and gives the steps to call the bank. The 1930 report
  is drafted.

Key line: "Saathi never claims a block it can't prove."

## Scene 9: consent dashboard (0:35)

**Phone A:** **More → Your data, your switch → Cash-flow alerts → Turn off**.

- The bank data fetched under that consent is deleted on the spot: **500 transactions, 2 accounts**. The card
  shows "No records held".
- Say: "That is also why the EMI warning and fraud shield stop. They only ever ran on data Rahul agreed to share
  for that purpose." Rahul can also download everything Saathi holds about him (`GET /me/export`) or delete his
  account (`DELETE /me`, confirmed with a fresh code).
- Close: the audit log is hash-chained: `curl http://localhost:8200/dev/audit/verify` → `"ok": true`.

## If something goes wrong

| Symptom | Fix |
|---|---|
| Alerts missing after a jump | **More → Run today's checks** (or `curl -X POST localhost:8200/dev/signals/run`). |
| "No current hospital admission was found for you." | The SOS was raised for **Myself**; pick **Baba** under **Who is this for?** The honest refusal is worth pointing out. |
| Scene 3 says already a member | You seeded with the circle; reseed with `?family_circle=false`. |
| Phone can't reach the API | `adb reverse tcp:8200 tcp:8200`, or for a physical phone on Wi-Fi set `SAATHI_API_URL` to the laptop's IP. |
| Anything else | Reseed (step 3 above): it replaces Rahul's and Baba's data and resets the story. |

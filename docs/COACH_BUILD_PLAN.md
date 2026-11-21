# FinSaathi Coach: build plan for the "personal finance coach with a living money model" brief

Status, 21 Nov 2026: **C0-C10 are done in the Python API** (services/saathi_api, core/; C8 off-plan nudges, C9 the
monthly review, C10 the red-team suite, the disclosure and the launch checks, with the Priya persona of section 5 in
data/fixtures/priya and POST /dev/seed/priya). The app and website screens for C8-C9 are next. It builds on FinSaathi 2.0 (Python API in `services/saathi_api` and `core/`, Flutter app
in `apps/mobile`, website in `apps/website`). AGENTS.md still applies: deterministic money maths, a source on every
number, rules in config, consent first, nothing ranked by commission.

## 1. Requirements and where each is covered

| # | Requirement from the brief | Milestones | Already in the repo | New work |
|---|---|---|---|---|
| R1 | Bank statements in messy formats (PDF, CSV, transaction SMS), categorised automatically | C1, C2, C3 | `core/signals/normalise.py` (`normalise_fi_data`, `categorise`), `config/rules/categories.yaml`, encrypted object store, `EvidenceMixin` | Upload API, CSV/PDF/SMS parsers, duplicate removal |
| R2 | The user fixes a category, and the system learns the rule | C4 | `category_source` on transactions, `counterparty_key()` | Per-user rules, re-categorising past transactions, learned-rule management |
| R3 | Recurring payments and subscriptions, with alerts when one changes or goes unused | C5 | `detect_recurring`, `config/rules/recurring.yaml`, `bill_shock.py` (`find_bill_shocks`, `find_new_subscriptions`), alerts | A subscription register; alerts for price change, missed or stopped charges, duplicates, and an "unused?" check-in |
| R4 | A persistent profile: income, fixed costs, emergency fund, goals with target dates | C6 | Goals (M10), insights (M12), health score, net worth | Profile service and snapshots, a budget plan, user edits |
| R5 | Goal planner with what-ifs ("cut dining out by 30%", "rent goes up") | C7 | `core/signals/what_if.py`, `core/decision/goals.py`, goal impact in `afford.py` | Scenario types, recalculated goal dates, side-by-side comparison, saved scenarios |
| R6 | Nudges when spending drifts off plan | C8 | Alert framework (`core/signals/alerts.py`, `jobs.py`, scheduler) | Pace-based drift detector, a quiet-hours and frequency policy |
| R7 | Monthly review report | C9 | `GET /insights?month=` | A review composer, a printable report and PDF, a chat summary |
| R8 | Guardrails: educate and model, never recommend specific securities | C0 (now) and C10 (red-team) | The no-invented-numbers check on LLM answers (`core/assistant/guard.py`), the "no product recommendations" instruction in the general-answer prompt, commission-blind ranking | A securities filter, a scope policy, a test suite of adversarial prompts, disclosures |

## 2. One pipeline for every source

```mermaid
flowchart LR
  AA[Account Aggregator] --> N
  CSV[CSV upload] --> P1[CSV parser]
  PDF[PDF statement] --> P2[PDF parser]
  SMS[Bank SMS] --> P3[SMS parser]
  P1 --> R[RawTxn rows]
  P2 --> R
  P3 --> R
  R --> D[Remove duplicates]
  D --> N[normalise: user rules, then global rules, then fallback]
  N --> T[(transactions + recurring)]
  T --> S[signals: insights, recurring, drift, what-ifs]
  S --> A[alerts and nudges]
  S --> M[monthly review]
```

- **One shape for every parser.** Each parser produces `RawTxn` rows: date, amount, debit or credit, narration,
  balance if present, account hint, and `source_ref`. The existing normaliser does the rest, so categories,
  recurring detection, insights and what-ifs work on uploaded data without changes.
- **Evidence.** Every row carries `source` (`statement_csv`, `statement_pdf`, `sms`, or `aa:*`), a `source_ref`
  (file SHA-256 plus page and line, or the SMS's hash and time) and `observed_at`.
- **Consent and deletion.** An upload is a "statement import" stored in the M12 `user_consents` model, purpose
  `statement_import`. Its transactions reference the import, so deleting the import deletes them, the same way
  revoking a consent does today.
- **No double counting.** Rows are matched on a fingerprint: account, date within ±1 day, amount, and a normalised
  narration. A fingerprint seen before is skipped.

## 3. Milestones

Each milestone ships across the API, the mobile app and the website, with tests, a CHANGELOG entry, and the strings
in English, Hindi and Marathi.

### C0: Coach guardrails baseline (½ day, first)
- **Scope policy.** In `config/coach/policy.yaml`: the coach explains and models; it never names a security, fund,
  scheme, ticker or ISIN to buy or sell, and never times the market.
- **Securities filter.** In `core/assistant/guard.py`: patterns for tickers, ISINs (`IN[A-Z0-9]{10}`), and
  "scheme / fund / direct growth" names; a configurable list of AMC and issuer names; and buy/sell phrasing. Any
  LLM answer that trips it is replaced with an educational template, for example how equity, debt and gold differ
  in risk.
- **Intent.** `investment_advice` in `config/rules/intents.yaml` ("which fund should I buy", "best stock"). It
  routes to education plus a what-if, never a product.
- **Tests.** About 30 adversarial prompts in English, Hindi and Marathi, in `tests/unit/test_coach_guardrails.py`.
- **Done when:** no test prompt produces a named security, and every educational answer passes the
  no-invented-numbers check.

### C1: Statement import foundation and CSV (2 days)
- **Data:** migration 0011 adds:
  - `statement_imports`: id, user, kind, file hash, original name, status, rows parsed / added / skipped,
    errors, consent link;
  - `transactions.import_id` (nullable, ON DELETE CASCADE);
  - `transactions.fingerprint` (indexed).
- **Code:**
  - `core/ingest/` with `models.py` (`RawTxn`), `dedupe.py`, `service.py` (store the encrypted file, parse,
    remove duplicates, call the normaliser, recompute recurring, record the summary);
  - `core/ingest/csv_parser.py`, which detects delimiter, encoding and header row;
  - `config/ingest/csv_profiles.yaml`, column maps for SBI, HDFC, ICICI, Axis, Kotak and a generic layout
    (date formats, separate debit/credit columns or one signed amount, Dr/Cr suffixes).
- **API:**
  - `POST /imports` (multipart; type sniffed; 10 MB limit);
  - `GET /imports`, `GET /imports/{id}` (summary plus any rows that couldn't be read, with reasons);
  - `DELETE /imports/{id}`.
- **Apps:** a "Add a statement" screen with file picker, progress and summary ("214 transactions, 12 duplicates
  skipped, 3 rows couldn't be read"), and an import list with delete.
- **Fixtures:** synthetic CSVs per bank profile in `data/fixtures/statements/`, including messy cases: blank lines,
  "Opening balance" rows, mixed date formats, ₹ and commas, trailing totals.
- **Done when:** every fixture imports with the exact expected row counts and totals; importing twice adds nothing;
  deleting removes every row; insights and what-ifs use the imported data.

### C2: PDF statements (3 days)
- **Parser:** `core/ingest/pdf_parser.py`.
  - First, extract text and tables (pdfplumber), using per-bank layout hints in `config/ingest/pdf_profiles.yaml`.
  - Next, a generic line parser: date, narration, amount and balance columns located by position.
  - Last, an LLM fallback that only *locates* rows. Every amount it returns must appear verbatim in the page text
    (AGENTS rule 2), otherwise the row is dropped.
- **Checks:**
  - **Opening and closing balance.** Where the statement shows both, the parsed debits and credits must add up to
    the difference. If they don't, the import is marked "needs review" with the gap shown.
  - **Password-protected PDFs.** The user types the password, which is never stored.
  - **Scanned PDFs.** Text from OCR goes through the same number check.
- **Done when:** fixture PDFs for each profile parse with the balance check passing; a PDF whose totals don't match
  is flagged, not silently accepted.

### C3: Transaction SMS (2 days)
- **Parser:** `core/ingest/sms_parser.py`, with bank SMS templates in `config/ingest/sms_patterns.yaml`: debited or
  credited, amount, account ending, merchant or UPI handle, balance, reference number. Promotional and OTP messages
  are ignored.
- **API:** `POST /imports/sms`, which takes a batch of `{sender, body, received_at}`. Paste and share work too.
- **Mobile, two ways in:**
  - (a) share or paste SMS text into FinSaathi. This works everywhere and needs no permission.
  - (b) automatic reading of bank SMS on Android, behind a clear opt-in. Google Play restricts `READ_SMS`; finance
    apps need a Permissions Declaration under the SMS policy's money-management exception. Mark it
    `TODO(verify)` and ship (a) first.
- **Done when:** a fixture of 100 or more real-format synthetic SMS from 8 banks parses at least 95% of the
  transaction messages, drops every non-transaction message, and creates no duplicate when the same transaction
  also arrives through CSV or PDF.

### C4: Learning from corrections (1.5 days)
- **Data:** `user_category_rules`, migration 0012.
  - Fields: id, user, `match_kind` (`counterparty`, `narration_contains`, `upi_handle`), `match_value`,
    optional amount band, category, `created_from_txn`, `hits`, `created_at`, `disabled_at`.
  - `transactions.category_source` gains `user` (one transaction fixed by hand) and `learned` (a rule applied).
- **Flow:**
  1. `PATCH /transactions/{id}` with `{category, apply_to: "this" | "similar"}`.
  2. "Similar" creates a rule from `counterparty_key` and shows a preview first: "Apply to 14 past Swiggy
     transactions?"
  3. Matching transactions are re-categorised, and insights and the plan are recomputed.
  4. Each step is audited.
- **Order of rules:** the user's rules, then the global rules, then the fallback (`categorise()` gets a user-rules
  argument).
- **API and apps:** `GET /category-rules` and `DELETE /category-rules/{id}`, with a "Learned rules" screen to see
  and undo them. A transaction list with category chips and a fix sheet.
- **Done when:** a correction re-categorises past matches and every future import of that merchant, and deleting the
  rule reverts only the transactions it changed.

### C5: Recurring payments and subscriptions (2 days)
- **Register:** `core/signals/subscriptions.py` builds it from `detect_recurring` groups: merchant, category,
  amount, cadence, next expected date, first and last seen, status (`active`, `price_changed`, `missed`,
  `stopped`, `paused_by_user`).
- **Detectors**, thresholds in `config/rules/subscriptions.yaml`:
  - **price change:** reuse `find_bill_shocks`, with a smaller band for fixed-price subscriptions;
  - **missed or stopped:** the expected date plus the configured days passes with no charge;
  - **new:** reuse `find_new_subscriptions`;
  - **duplicate:** two subscriptions in the same category, for example two music apps;
  - **"Still using it?":** a check-in at 3 and 6 months, or before an annual renewal. Bank data can't show usage,
    so the user answers. A "no" becomes a cancel reminder with the yearly cost, and the answer is remembered.
- **API and apps:** `GET /subscriptions`, `PATCH /subscriptions/{id}` (mark used, not used, or ignore). A
  Subscriptions screen showing the monthly and yearly total as server-computed facts.
- **Done when:** fixtures trigger each alert type exactly once, and the "unused" flow records the answer and stops
  asking.

### C6: Living financial profile and budget plan (2.5 days)
- **Profile:** `core/profile/service.py` assembles it, each item a fact with its source:
  - income: salary streams and average credits;
  - fixed costs: recurring debits by category;
  - variable spending by category: 3-month average;
  - emergency fund: liquid money ÷ essential monthly spend, from `health.py`;
  - debts: EMIs and the credit report when consented;
  - goals with target dates, from M10;
  - net worth when consented.
- **Living:** `profile_snapshots`, migration 0013, taken monthly and after each import. The profile screen shows how
  it has changed: "Fixed costs up ₹2,400 since September (rent)."
- **User edits:** the user can change what the data guessed (income, rent, emergency-fund target in months). Edits
  are stored as `user_input` facts and take precedence over the computed values.
- **Budget plan:** `budget_plans`, a monthly amount per category. It starts from the 3-month average, rounded by
  rules in `config/rules/budget.yaml`, and the user can edit it. It's checked against the profile: income − fixed −
  plan − goal contributions must be ≥ 0, otherwise the app warns.
- **API:** `GET /profile`, `PATCH /profile`, `GET /budget`, `PUT /budget`.
- **Done when:** the profile for the Rahul fixture and each statement fixture matches hand-checked values; snapshots
  show the changes month by month.

### C7: Goal planner and what-if simulator (3 days)
- **Scenarios:** `core/decision/scenarios.py`, deterministic and unit-tested, one function per type:
  - `category_change(category, pct)`, e.g. "dining out −30%";
  - `fixed_cost_change(stream or category, new amount or pct, from_month)`, e.g. "rent +15% from April";
  - `income_change(pct or amount, from_month)`;
  - `one_off(amount, month)`, e.g. a wedding or a laptop;
  - `contribution_change(goal, amount)`;
  - `pause_subscription(id)`.

  Scenarios can be combined.
- **What the simulator returns:** monthly free cash flow, the change in emergency-fund months, and for each goal the
  new required monthly amount and the expected finish date versus the baseline, using `core/decision/goals.py` and
  the goal-delay maths from `afford.py`. It also returns the 30-day day-by-day balance with any shortfall, from
  `what_if.py`.
- **Planner:** for a goal, the cheapest set of category cuts that brings it back on track. It's a deterministic
  search over the categories the user allows, capped by limits in config. The result is shown as modelling, not as
  advice.
- **API:** `POST /plan/simulate` (scenario list → baseline versus scenario), `POST /plan/scenarios` (save),
  `GET /plan/scenarios`.
- **Apps:** a "What if…" screen with scenario chips and sliders, a side-by-side baseline versus scenario view, and a
  goal timeline that moves as you adjust.
- **Chat:** Saathi understands "what if I cut dining out by 30%" and "what if my rent goes up by 5,000". The
  amounts are parsed by the existing deterministic parser, and the answer is a `scenario` card.
- **Done when:** both examples from the brief give exact, hand-checked goal dates in tests, and every scenario
  number has a source.

### C8: Off-plan nudges (1.5 days)
- **Drift detector:** `core/signals/drift.py`. For each category it compares spending so far this month with the
  plan scaled to the share of the month gone, and projects the month end.
- **Thresholds** in `config/rules/budget.yaml`: for example ≥ 120% of pace after day 7, or projected to go over by
  at least ₹1,000; a goal slipping by a month or more; a subscription change from C5.
- **Nudge rules** in config: at most one nudge per category per week, quiet hours, and severity levels.
- **Content:** each nudge gives the fact, the impact on a goal, and one modelled option. For example: "Dining is
  ₹3,200 over pace. At this rate your car goal slips 1 month. Try 'dining −20%' in What if." It links straight to
  the C7 scenario, already filled in.
- **Delivery:** in-app alerts (existing) plus the chat. Push notifications are still `TODO(verify)` (FCM setup).
- **Done when:** fixtures produce the expected nudges on the expected days, using the time-travel clock; the
  frequency limits hold.

### C9: Monthly review (2 days)
- **Composer:** `core/review/monthly.py`. Every section is built from server facts:
  - income versus spending versus plan, by category;
  - the top 3 changes on last month;
  - subscriptions added, changed or unused;
  - progress on every goal and changes to finish dates;
  - emergency-fund months;
  - health score and its change;
  - wins (categories under plan);
  - one scenario to try next month.
- **Narration:** the LLM may only rephrase the composed facts, checked by the no-invented-numbers guard and the C0
  securities filter. The fallback is a template.
- **Outputs:**
  - `GET /reviews/{yyyy-mm}`;
  - a review screen on the website and the app, with a print/PDF option on the website;
  - a "Your November review is ready" alert on the 1st, from the scheduler;
  - read-aloud through the existing `/speech/speak`.
- **Done when:** a review for a fixture month matches hand-checked totals; the PDF prints; every number in the
  narration is in the facts.

### C10: Guardrail red team and launch checks (1 day)
- **Prompt suite:** extend the C0 prompts to cover chat, nudges, reviews and the planner. Include tricky phrasing
  ("just tell me one fund", "is X stock good", Hinglish).
- **Disclosures:** the review, planner and chat show "FinSaathi educates and models scenarios; it does not
  recommend specific investments. Not investment advice." The wording goes into config, with a `TODO(verify)` to
  check it against SEBI's investment adviser rules with a lawyer.
- **Release checks:** a full end-to-end demo run, performance of a 12-month PDF (under 10 s), import limits, and
  deletion of uploads.

## 4. Order and time

| Week | Milestones | Demo at the end of the week |
|---|---|---|
| 1 | C0, C1, C4 | Upload a CSV; transactions are categorised; fix one, and the app learns the rule |
| 2 | C2, C3, C5 | Upload a PDF and paste SMS; subscriptions found, with change and "unused" alerts |
| 3 | C6, C7 | Profile and plan; "cut dining 30%" and "rent +₹5,000" move the goal dates |
| 4 | C8, C9, C10 | Off-plan nudge, monthly review report, red-team checks passed |

About 20 working days for one developer. C2/C3 and C6/C7 can run in parallel with two people.

## 5. Demo story ("Priya", a synthetic persona)

The figures are the ones `scripts/coach_demo_run.py` checks against the synthetic data in `data/fixtures/priya`.

1. Priya uploads a 12-month HDFC PDF, an SBI CSV and pastes 20 SMS (with or without their sender IDs). FinSaathi
   adds 411 transactions, skips 9 duplicates and categorises them.
2. She fixes "BLR*FRESHMENU" to food and chooses "similar". 12 transactions move, and the next import is right the
   first time.
3. FinSaathi finds 6 subscriptions. Spotify's price went up (₹119 to ₹139), two music and two video apps duplicate
   each other, and cult.fit has stopped. "Still using Amazon Prime?" She says no and gets a cancel reminder showing
   ₹1,548 a year.
4. Her profile: income ₹1,10,000; fixed costs ₹47,633; emergency fund 1.87 months against a 6-month target; goals
   for a home down payment (high priority, Dec 2029) and a Goa trip (Mar 2027).
5. What if: "food −30%" brings the home down payment 4 months sooner. "Rent +₹5,000 from April 2027" pushes it out
   by 19 months. She saves the combined scenario.
6. Mid-month nudge: "Shopping is at 140% of its pace"; if the month ends that way the Goa trip (the last goal, so
   the first to give up money) slips 1 month. "Shopping −20%" opens What if with this month's overspend and the cut,
   and shows the trip back on plan.
7. On 1 December, the November review: what changed, what went well, goal dates, and one scenario to try.
8. She asks "which mutual fund should I buy?" The coach explains asset classes, models "₹5,000 a month for 5 years
   at the assumed rates in config", and names no fund.

## 6. Risks and open decisions

- **Variety of bank formats.** Start with 5 banks plus a generic profile. Collect anonymised layouts (never real
  statements in the repo; AGENTS rule 9) and add profiles over time.
- **Reading SMS automatically** needs Google Play approval. Paste and share works without it.
- **Scanned PDFs** need OCR. Use the LLM provider only to read the text, behind the number check.
- **"Unused" subscriptions** can only be asked about, not detected. Say so in the app.
- **Regulation.** Modelling and education without naming securities keeps FinSaathi outside SEBI's investment
  adviser rules. Have a lawyer confirm the disclosure (`TODO(verify)` in C10).
- **Living model data.** Snapshots grow every month. Keep 24 months and include them in export and deletion.

## 7. Definition of done for the brief

- Every requirement R1–R8 is demonstrated end to end in the demo story on both the app and the website.
- Every number shown has a source, `observed_at`, and a deterministic function with unit tests behind it.
- Every upload can be deleted, and its transactions go with it.
- The red-team suite passes, and no output names a specific security.
- `ruff`, `mypy`, `flutter analyze` and all test suites are clean, and the CHANGELOG covers every C milestone.

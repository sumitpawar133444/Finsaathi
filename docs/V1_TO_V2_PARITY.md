# FinSaathi: v1 features, v2 coverage and the plan to merge them

Status, 15 Nov 2026: **M9, M10, M11, M12 (API) and M15 (voice) are done** (see CHANGELOG.md). M12's app screens,
M13, M14, M16 and M17 are next. Status, 21 Nov 2026: **FinSaathi Coach C0-C10 are done in the Python API**
(docs/COACH_BUILD_PLAN.md; the C8-C10 API is at the end of this file). Sources:
- v1: the Node API in `services/api`, the web app in `apps/web`, the playbooks in `playbooks/*.yaml` and the
  fixtures in `data/fixtures`;
- v2: the Python API in `services/saathi_api` and `core/`, the Flutter app in `apps/mobile`, and the website in
  `apps/website`.

## 1. What v1 does

**v1 is a general money assistant.** The user types or speaks any money worry, and Saathi works out which of ten
"journeys" it is. It asks only for what it still needs, then gives a costed plan with sources, or an answer.

| # | v1 feature | What the user gets | Main v1 code |
|---|---|---|---|
| 1 | **Money SOS chat** (10 journeys) | Hospital bill, unclear bill, UPI fraud, failed-payment refund, EMI before salary, term-life check, "can I afford X" (iPhone, car, bike, house…), savings goal, talk to a human, and general questions (spending, cash shortfall, net worth, money Q&A). Hinglish and 11 Indian languages. | `services/api/src/assistant/{nlu,turn,records,language}.ts`, `apps/web/src/pages/Saathi.tsx` |
| 2 | **Conversations** | Saved chats with titles; reopen, rename, delete; quick-reply chips; cards for plan, gap, transactions, bill check, afford and goal draft | `routes/cases.ts`, `components/chat/*` |
| 3 | **Plan, "Why this plan?", sources** | Deterministic options scored on cost, risk, time and effort, never commission. A plain explanation, and the source of every figure. | `decision.ts`, `hospitalDecision.ts`, `coverage.ts`, `CasePanel.tsx` |
| 4 | **Goals** | Create, edit, pause, complete and delete goals (emergency fund, home, vehicle, education, wedding, travel, retirement, debt, custom). Shows progress, monthly need, expected finish and whether it's on track. Goals can be created from chat, and purchases are weighed against goals. | `goals.ts`, `routes/money.ts`, `pages/Goals.tsx` |
| 5 | **Can I afford it?** | Verdict (yes, yes with a plan, not now) for cash, wait-and-save, card EMI, personal loan, or vehicle loan at 20%, 10% or 0% down. EMI-to-income and free-cash rules. | `afford.ts`, `AffordCard.tsx` |
| 6 | **Loans and KFS** | Loan options inside plans (exact-gap plan, personal, pre-approved, bridge, card EMI, vehicle) with EMI, APR, fees and the Key Fact Statement, including the 3-day cooling-off period. Then "Apply" with approval. The 6 offers are synthetic, from one unnamed lender. | `decision.ts` (`calculateEmi`, `calculateApr`), `products.ts`, `ProductOffer.tsx`, `data/fixtures/lending_offers.json` |
| 7 | **Insights** | Income, spending, savings, upcoming bills, debt; charts; "Saathi noticed" tips; a financial health score out of 100 | `insights.ts`, `pages/Insights.tsx` |
| 8 | **Assets and net worth** | Link holdings by PAN (with consent). Net worth, allocation, 6-month trend, liquid money. | `holdings.ts`, `AssetsCard.tsx` |
| 9 | **Cash-flow forecast** | 30-day balance with what-ifs (salary late by N days, skip a bill). The cheapest fix: shift the EMI, pay the card minimum, defer a bill, use savings, or a bridge loan. | `forecast.ts`, `ForecastCard.tsx` |
| 10 | **Credit health** | Score from 300 to 900 with factors, and simulations: pay the card down to 10%, take a small loan, miss an EMI, close the oldest card | `credit.ts`, `CreditScoreCard.tsx` |
| 11 | **Financial Twin** | One sourced picture of assets, debts, cash flow, cover, goals and household that feeds everything else | `twin.ts` |
| 12 | **EMI shortfall** | Shift the due date, use savings, a bridge loan for the exact shortfall, or let it bounce (with its real cost) | `playbooks/emi_shortfall.yaml` |
| 13 | **Term life check** | Cover need (10× income + debts − liquid assets − existing cover), premium estimate, 10%-of-free-cash rule | `insurance.ts`, `playbooks/term_life.yaml` |
| 14 | **Resolution Passport** | "Tell it once": the story, facts, sources, calculation, documents and consents in one printable or copyable page | `passport.ts`, `passportPrint.ts` |
| 15 | **Specialist desk** | Support queue: claim a case, add notes, verify documents, recommend an option, resolve. Specialists can't approve or move money. | `support.ts`, `SupportQueue.tsx`, `SpecialistDesk.tsx` |
| 16 | **Voice** | Sarvam speech-to-text and text-to-speech; the browser's speech recognition as fallback | `routes/evidence.ts`, `voice.ts` |
| 17 | **Documents** | Upload a bill or policy, extract the text (OCR for photos, with consent), confirm the total | `documents.ts`, `billParser.ts` |
| 18 | **Alerts** | EMI shortfall, failed debit not refunded, unusual debit | `alerts.ts` |
| 19 | **Consents, privacy, settings** | Per-case and standing consents (records, AI, voice), connected services, language, theme | `More.tsx` |

## 2. What v2 already covers

v2 is built for money emergencies, and in more depth than v1:
- Account Aggregator consent with deletion when a consent is revoked;
- readiness score;
- four alert detectors;
- Family Circle with scopes;
- hospital Money SOS with live timeline and approval;
- cashless navigator;
- Scam SOS;
- claim appeals;
- money owed (RBI deadlines and compensation);
- encrypted emergency vault;
- hash-chained audit log;
- OTP sign-in;
- the Flutter app and the website in English, Hindi and Marathi.

## 3. Gap: v1 features missing from v2

| v1 feature | In v2? | Gap |
|---|---|---|
| General Money SOS (any money worry) | **No.** `POST /cases` accepts hospital text only and returns 422 for everything else. | Assistant with intent routing, slots and every journey |
| Conversations and chat history | No | Conversation API and chat screen |
| Goals | **No** | Whole feature |
| Can I afford it? (car, phone, house…) | No | Whole feature |
| Loan comparison with lenders and rates | Partly: one synthetic lender, rates in code | Lender catalogue in config with sources, comparison, KFS |
| EMI shortfall plan | Alert only (EMI may bounce) | Plan with options and approval |
| Term life check | No | Whole feature |
| Insights (spending, health score) | **Yes (M12, API)**: `GET /insights`, tips, financial health score, `insights` card in chat | App screens |
| Assets and net worth | **Yes (M12, API)**: `GET /net-worth` from mock AA holdings (deposits, FDs, mutual funds, shares) and the credit report's loans | PPF/EPF (no confirmed AA FI type), a trend (needs Saathi's own monthly readings), app screens |
| Credit health and simulator | **Yes (M12, API)**: `GET /credit`, `POST /credit/simulate`, mock bureau only | A licensed bureau partner (M17), app screens |
| Forecast what-ifs | **Yes (M12, API)**: `GET /cashflow/what-if`, 30 days, salary delay, skipped bills, priced fixes | App screens; M16 "salary-late shield" builds on it |
| Resolution Passport | No | Passport and export |
| Specialist desk | No (`apps/console` is a placeholder) | Human Saathi console |
| Voice (Sarvam) | **Yes** (M15): Sarvam speech to text and read-aloud behind `SpeechProvider`/`SpeechSynthesizer`, per-request consent, Listen in both apps | Chat replies beyond en, hi and mr |
| UPI fraud dispute and failed refund | **Yes**, as Scam SOS and money owed | — |
| Hospital SOS | **Yes**, deeper than v1 | — |

## 4. Proposed differentiators

Each one builds on something FinSaathi already does well: sourced numbers, approval before action, family, and
Indian languages.

1. **Ask anything, one plan back:** one Money SOS for every money worry ("I want to buy a car", "salary is late",
   "my bill doubled"). Every answer comes back as a costed plan with sources, never a sales pitch.
2. **Honest loan comparison:** lenders ranked only by what the loan really costs the user (EMI, total interest,
   fees, APR), never by commission. Each rate shows where it came from and when it was checked. Comparison sites
   rank by payout; FinSaathi can't, by design.
3. **Loan offer X-ray:** photograph or paste a loan offer or KFS. FinSaathi computes the real APR from the fees, finds
   charges the KFS doesn't show, and checks the cooling-off period.
4. **Goal-aware purchases:** "Buying this car delays your daughter's education goal by 7 months." Also the true
   monthly cost of owning the car: EMI, insurance, fuel and upkeep from benchmarks in config.
5. **Salary-late shield:** a what-if on the forecast ("salary 6 days late") that finds the cheapest fix before
   anything bounces. It ties together the cash-flow forecast, EMI shortfall and bridge options.
6. **Resolution Passport:** tell your story once, then share it with the hospital, insurer, bank or a Human Saathi
   as one page with sources.
7. **Family money view:** with scopes, a child sees a parent's readiness and goals, and can start Money SOS or a
   goal for them (never moving their money).

## 5. Milestones

AGENTS.md says to work one milestone at a time. Each milestone ends with tests, the CHANGELOG, and both apps
updated with the current simple UI.

| Milestone | Scope | Done when |
|---|---|---|
| **M9 Assistant** | `POST /assistant/messages` with conversations, deterministic intent routing (v1 journeys and keywords, LLM fallback with the number guard), slots, cards; chat screen on mobile and web; the existing hospital SOS, Scam SOS and appeals reached from chat | Any money worry gets a journey or a sourced general answer; no 422 for non-hospital text |
| **M10 Goals** | Model and migration, `core/decision/goals.py` (v1 maths), CRUD API, screens, goal draft from chat, goals in readiness and Home | v1 goal tests ported and passing |
| **M11 Loans and affordability** | `config/rules/lenders.yaml` (lender, product, rate range, fees, tenure, source, last_verified), comparison by total cost, APR, KFS view, cooling-off; "Can I afford it?" with scenarios and goal impact | Car, phone and house questions give a verdict and a lender list with rates and sources |
| **M12 Insights and money picture** — **done (API)** | Spending KPIs and tips, financial health score, net worth from AA holdings, forecast what-ifs, credit health (mock bureau) | v1 insight, forecast and credit tests ported. Done: `GET /insights`, `GET /cashflow/what-if`, `GET /net-worth`, `/credit` (consent, estimate, simulate), three new AA templates and a credit-report consent, chat cards `insights`, `what_if`, `net_worth`, `credit` (migration 0010). Still open: the app screens |
| **M13 More plans** | EMI shortfall plan (due-date change and bridge through the lender tools, with approval), term life check, Resolution Passport with PDF export | Riya's EMI demo and Neha's term check work end to end |
| **M14 Human Saathi console** | `apps/console`: queue, claim, notes, verify, recommend, resolve; handoff from any case | Specialist cannot approve or call write tools (tested) |
| **M15 Voice and languages** — **done (voice)** | Sarvam STT and TTS adapters behind the existing interface; more Indian languages for chat | Voice works with a key; mock without. Done: `integrations/speech/sarvam.py` (speech to text with auto-detected Indian languages, read-aloud), `POST /speech/speak`, per-request voice consent with audit and rate limits, Listen and the consent dialog in both apps, `scripts/sarvam_smoke.py`. Still open: chat replies in languages beyond en, hi and mr |
| **M16 Differentiators** | Loan offer X-ray, salary-late shield, family money view | — |
| **M17 Production** | Real partner adapters where contracts exist, load and security review, store release, retire the v1 app | v1 parity checklist above is all "Yes" |

## 6. Decisions (15 Nov 2026)

- **Lender data:** real banks and NBFCs with the rate ranges published on their own websites. They're shown as
  "indicative, checked on <date>", with a link to the lender. FinSaathi compares; the user applies on the lender's
  site. Rates live in `config/rules/lenders.yaml` with `source` and `last_verified`, ranked by total cost only.
- **Differentiator for now:** the honest loan comparison, in M11. The others stay on the list for M16.
- **Order:** M9 assistant, then M10 goals, then M11 loans and affordability.
- **Still open:** credit-bureau and AA holdings data start as mocks. v1 stays running until M17 ("Don't break v1").

**M12 decisions (15 Nov 2026):**
- **One consent per purpose, again.** Insights (`insights`, purpose `spending_insights`), what-ifs (`what_if`,
  `cashflow_what_if`) and net worth (`net_worth`, `net_worth`) each have their own template and their own gateway
  tool, which can serve only that purpose. No existing template was widened.
- **What-ifs get their own consent.** The cash-flow alerts template says: "Watch your bank balance so Saathi can
  warn you before an EMI bounces, a bill shocks you or a payment looks like fraud, and work out what you can pay now
  in a Money SOS." That promises warnings and Money SOS. A what-if the user asks for, with a ranked list of fixes
  that can include using savings or taking a loan, is a different use, so it is not stretched to cover it.
- **The financial health score is not the readiness score.** Readiness (§6.1, 0-100) asks "how ready is the family
  for an emergency": emergency fund against *essential* spending, health cover against the city's hospital costs,
  debt load, Family Circle and vault, protection hygiene; it is rounded down and stored daily. The health score
  (v1's, 0-100) asks "how healthy is the everyday money this month": savings rate (30), EMI burden (25), emergency
  fund against *all* spending (25) and cash before salary (20); it is computed on read for the month shown. They can
  disagree: Rahul's readiness is 62, his November health score 38 (he spent more than he earned).
- **Credit reports need a licensed partner.** Only a mock bureau exists, with a synthetic report; production
  answers 503. The score is Saathi's estimate (saathi-credit-v1), labelled "not your bureau score". The consent is a
  record Saathi keeps itself (`user_consents`), not an AA consent, and says the report is also used to count loans
  in net worth.
- **PPF and EPF are not in net worth yet.** No FI type the templates use, nor Setu's list as read, carries them; the
  net-worth view lists them under `not_covered` instead of guessing.

## 7. M9 API contract (assistant)

All endpoints need sign-in. Text in replies is in the user's language (en, hi, mr). Every number in a reply is a
fact with `source`, `source_ref` and `observed_at`.

- `POST /assistant/messages` with `{text, conversation_id?}` → 201
  `{conversation: ConversationSummary, user: Message, reply: Message}`. With no `conversation_id`, a new conversation
  starts.
- `GET /assistant/conversations` → `[ConversationSummary]`, newest first.
- `GET /assistant/conversations/{id}` → `{...ConversationSummary, messages: [Message]}`.
- `PATCH /assistant/conversations/{id}` with `{title}` → `ConversationSummary`.
- `DELETE /assistant/conversations/{id}` → 204.

`ConversationSummary`: `{id, title, intent, created_at, updated_at, last_message}`.

`Message`: `{id, role: "user"|"saathi", text, intent, created_at, facts: [Fact], actions: [Action], card}`.
- `Fact`: `{key, label, value, source, source_ref, observed_at}`.
- `Action`: `{kind: "open"|"reply", label, route?, params?, reply?}`.
- `route` is one of: `sos`, `scam_sos`, `money_owed`, `appeal_new`, `hospitals`, `consents`, `alerts`,
  `readiness`, `help`, `goals`, `afford`, `loans` (M11), and `insights`, `net_worth`, `credit`, `what_if` (M12).
- `card`: `{type, data}` or null. The types are `readiness`, `cashflow`, `goal_draft` (M10), `afford` and
  `loan_compare` (M11), and `insights`, `net_worth`, `credit`, `what_if` (M12).
  - `goal_draft`: `{name, type, target_amount, target_date, current_savings, required_monthly}`. Amounts are
    decimal strings in rupees (`"1000000.00"`), `target_date` is the last day of the month the user named, and
    `current_savings` is `"0.00"`. `required_monthly` comes from `core/decision/goals.py`, and its fact
    (`source: saathi_calculation`, `source_ref: core.decision.goals:required_monthly`) is in `facts` with
    `months_left` and `target_date`.

Intents: `hospital`, `scam`, `refund`, `appeal`, `cashless`, `emi`, `cashflow`, `readiness`, `afford`, `loan`
(M11), `what_if`, `net_worth`, `credit` (M12), `goal`, `protection`, `specialist`, `greeting`, `general`.

Goals in chat (M10), both under the `goal` intent:
- **Goal draft:** once the amount and the target month are known, the reply has the `goal_draft` card and one
  action: `{kind: "open", route: "goals", label: "Create this goal", params: {name, type, target_amount,
  target_date}}`. The type comes from the user's words (`config/rules/goal_types.yaml`, `custom` if nothing
  matches). The name is the thing they named ("Car"), or the type's label in their language. Amounts above the cap
  in `config/rules/goals.yaml` are refused, and Saathi asks for a smaller one.
- **Goals summary:** "show my goals" or "how are my goals doing" (the `goal_summary` phrases in
  `config/rules/intents.yaml`, with no amount or date) gets a reply with the number of active goals, the total still
  to save and the total monthly need. These are facts `active_goals`, `total_remaining` and `total_monthly_need`
  (`source: saathi_calculation`). The reply has no card and one action:
  `{kind: "open", route: "goals", label: "See my goals", params: null}`. With no active goals, Saathi asks what the
  user is saving for. A summary leaves nothing pending in the conversation.

### Loans and "Can I afford it?" (M11)

**Lender data.** `config/rules/lenders.yaml` lists real banks and NBFCs (SBI, HDFC Bank, ICICI Bank, Axis Bank,
Kotak Mahindra Bank, Bank of Baroda, PNB, Bajaj Finance, Tata Capital, LIC Housing Finance) with the rate ranges and
processing fees published on their own websites, each with the exact page (`url`) and the day it was read
(`last_verified`, 15 Nov 2026). No aggregator site is a source; figures we could not read on the lender's page are
left out and marked `TODO(verify)`. When a lender advertises only a "from" rate, the range is the one it says it
actually charged last quarter (`rate_basis: disclosed_range`), or the highest rate is left empty. Processing fees
include GST when the lender quotes them before GST; documentation, stamp duty and other charges are not included.
The loader forbids any other field, so no commission, payout or margin can be stored. Loans are ranked by
**worst-case total cost** (interest at the highest published rate plus the highest fee): users can't know where in
the range they will land, and this doesn't reward teaser "from" rates. Ties go to the best case, then the name;
products with no published highest rate come after those with one; products that can't lend the amount or tenure
come last with the reason. Every response carries the disclaimer: "Indicative rates published by each lender; your
rate depends on the lender's assessment. FinSaathi earns nothing from these lenders and does not rank by
commission." Users apply on the lender's own site; FinSaathi only compares.

**Endpoints** (all need sign-in; amounts are decimal strings in rupees):
- `GET /lenders` → the catalogue: `{source, last_verified, disclaimer, ranking, ranking_rationale, gst_pct,
  gst_source, default_tenure_months, tenure_months_limits, lenders: [{id, name, kind, website, products: [{category,
  name, rate_min_pct, rate_max_pct, rate_basis, rate_note, processing_fee: {plus_gst, slabs}, tenure_months_min,
  tenure_months_max, amount_min, amount_max, url, also_from, last_verified}]}]}`.
- `GET /loans/compare?category=personal|car|two_wheeler|home&amount=&tenure_months=` → `{category, amount,
  tenure_months, disclaimer, ranking, ranking_rationale, gst_pct, catalogue_last_verified, quotes: [Quote]}`. 422 for
  an amount of 0 or less, an unknown category, or a tenure outside `tenure_months_limits` (3 to 360). The tenure
  defaults to the category's `default_tenure_months` (personal 24, car 60, two-wheeler 36, home 240).
- `Quote`: `{rank, lender_id, lender_name, lender_kind, product, category, principal, tenure_months, rate_min,
  rate_max, rate_basis, rate_note, emi_min, emi_max, interest_min, interest_max, fee_min, fee_max, fee_plus_gst,
  total_cost_min, total_cost_max, apr_min, apr_max, eligible, ineligible_reason, url, also_from, last_verified,
  source_ref}`. `*_max` fields are null when the lender publishes no highest rate.
- `POST /afford` with `{item, price, category?, down_payment?, monthly_income?, monthly_expenses?, existing_emis?,
  savings?}` → `{item, category, price, down_payment, tenure_months, verdict: "yes"|"yes_with_plan"|"not_now"|null,
  recommended, scenarios: [Scenario], context, goal_impact, quotes: [Quote], data_source:
  "accounts"|"you_entered"|"mixed"|null, needs, rules_source, facts, disclaimer, ...}`. The category comes from the
  item's words when left out (`config/rules/affordability.yaml`). Typed numbers win; missing ones come from account
  data only under an active consent from its own `affordability` template (purpose `affordability_check`; deposit
  summary and transactions, six months, one-time, 30 days). No other consent, including cash-flow alerts, covers
  it. The read goes through the gateway tool `aa.fetch_afford_data`, which can serve only that purpose and is
  audited; without that consent nothing is called. Revoking the consent deletes the data fetched under it.
  Without income and spending from either, `verdict` is null, `scenarios` is empty and `needs` lists
  `monthly_income` and/or `monthly_expenses`; EMIs and savings not given are taken as 0 (fact source
  `saathi_default`). 422 for a price of 0 or less, a down payment above the price, or unknown fields.
- `Scenario`: `{id, kind: "cash"|"wait"|"loan", status: "comfortable"|"manageable"|"high_stress"|"not_possible",
  reason, upfront, savings_after, down_payment, principal, tenure_months, emi_min, emi_max, total_cost_min,
  total_cost_max, emi_to_income, wait_months, monthly_saving, lender}`. Loan scenarios use the best-ranked eligible
  lender and are judged at its highest published rate: cars and two-wheelers at 20%, 10% and 0% down (`loan_20_down`,
  ...), homes at the RBI minimum down payment (`loan_min_down_payment`), anything else a personal loan (`loan`), or
  the user's own down payment (`loan_your_down_payment`). A wait longer than `wait_long_months` (36) is
  `not_possible` with reason `wait_too_long` and `wait_months` null; the limit is the fact `wait_long_months`
  (source `saathi_config`, source_ref `config/rules/affordability.yaml:wait_long_months`), which the apps put in a
  sentence ("Saving up would take more than 3 years at your current free cash").
- `goal_impact`: for the highest-priority active goal (not the emergency fund) with a monthly contribution, `{goal_id,
  goal_name, contribution, monthly_room, reduced_contribution, affected, commitment_months, months_before,
  months_after, delay_months, finish_before, finish_after}`, or null. Only the recommended plan has one, so never a
  not-possible wait; `delay_months` is at most the plan's `commitment_months`.

**In chat:**
- `afford` with an item and a price: the verdict in the reply text, card `{type: "afford", data: {item, category,
  price, verdict, data_source, recommended: Scenario, goal_impact, quotes: [top 3, compact], disclaimer}}`, and
  actions `{route: "afford", label: "See all options", params: {item, price, category}}` and `{route: "loans",
  params: {category, amount}}`. Without consent or typed numbers, the reply asks for monthly income and spending and
  the actions are `afford` (same params) and `{route: "consents", params: {template: "affordability"}}`; no
  account data is read.
- `loan` ("personal loan", "home loan chahiye", "best interest rate", "पर्सनल लोन चाहिए", "गृहकर्ज हवे"): Saathi
  asks for the amount if it's missing, then replies with the cheapest lender at its highest published rate, card
  `{type: "loan_compare", data: {category, amount, tenure_months, quotes: [top 3 eligible, compact], disclaimer,
  ranking}}` and the action `{route: "loans", params: {category, amount, tenure_months}}`. The category comes from
  the message's words, else the item already mentioned, else personal.

### Insights and the money picture (M12)

**Consents.** Each feature reads account data only under an active consent from its own template
(`config/rules/aa_consents.yaml`), through a gateway tool that serves only that purpose and audits the read:

| Feature | Template | Purpose | FI types, consent types, range | Fetch, validity, data life | Gateway tool |
|---|---|---|---|---|---|
| Insights | `insights` | `spending_insights` | DEPOSIT; summary and transactions; 6 months | periodic daily, 90 days, 90 days | `aa.fetch_insights_data` |
| What-ifs | `what_if` | `cashflow_what_if` | DEPOSIT; summary and transactions; 6 months | one time, 30 days, 30 days | `aa.fetch_what_if_data` |
| Net worth | `net_worth` | `net_worth` | DEPOSIT, TERM_DEPOSIT, MUTUAL_FUNDS, EQUITIES; summary only; 1 month | periodic daily, 90 days, 90 days | `aa.fetch_holdings` |

Purpose codes (102, 105, 101) and the TERM_DEPOSIT and EQUITIES names are `TODO(verify)` with the AA. Without the
consent, the endpoint answers **403** `{detail, needs_consent: <template>, purpose}` and nothing is read. Revoking a
consent deletes what was fetched under it, holdings included. The credit report has its own consent, kept by Saathi
(`user_consents`, purpose `credit_report`, `used_by: [credit_health, net_worth_liabilities]`, the words agreed to,
`granted_at`, `revoked_at`); every step is audited (`credit.consent_granted`, `credit.report_fetched`,
`credit.report_read`, `credit.consent_revoked`). All endpoints need sign-in; amounts are decimal strings in rupees;
every number is a fact with `source`, `source_ref` and `observed_at`.

- `GET /insights?month=YYYY-MM` (default: the last whole month) → `{month, month_label, period, complete, as_of,
  data_window, income, spending, invested, savings, savings_rate, categories: [{category, amount, previous,
  change}], month_over_month: {previous_month, previous_spending, change, change_pct} | null, upcoming: {days, total,
  count, items: [{id, label, category, kind, amount, due_date, fact_key}]}, debt: {monthly_emis,
  emis_paid_this_month, emi_to_income, loans}, emergency_fund: {liquid, average_spending, months, window, goal},
  salary, health: {score, max, band, label, parts: [{key, label, points, max_points, measure}], rules_source, about},
  tips: [{id, kind, tone, title, detail, ask, data, fact_keys}], rules_source, facts}`. Income leaves out transfers,
  refunds and interest; spending leaves out transfers to yourself and investments (EMIs are in). Tips
  (`config/rules/insights.yaml`): `spending_change` (5% or more), `emi_due` (within 7 days), `shortfall` (the EMI
  predictor), `emergency_fund` (under 3 months of spending, or under the emergency-fund goal), `policy_renewal`
  (within 30 days; vault-uploaded policies only). 422 for a bad, future or pre-consent month; 404 when the consent
  holds no data yet.
- **Health score** (`core/signals/health.py`, `config/rules/health.yaml`, v1's weights): savings rate 30 (full at
  20%), EMI burden 25 (none at 40% of income), emergency fund 25 (full at 6 months of spending), cash before salary 20
  (the share of bills due before the next salary the balance covers). Bands: 75+ `healthy`, 50+ `fair`, else
  `needs_attention`. See §6 for how it differs from the readiness score.
- `GET /cashflow/what-if?salary_delay_days=0..20&skip=<id>,<id>` → `{as_of, horizon_days: 30, from, to, scenario:
  {salary_delay_days, skip}, account, salary: {id, label, amount, usual_date, expected_date} | null, daily_spend,
  recurring: [{id, label, category, kind, amount, usual_day, flexible, skipped}], days: [{date, balance, events}],
  shortfall: {amount, first_date, first_amount, lowest_date, lowest_balance}, without_what_if, fixes: [Fix],
  unavailable: [{kind, reason}], cheapest_plan, cheapest_plan_without_loan, other_accounts, spare_savings,
  rules_source, method, facts}`. `skip` takes `recurring[].id`. `Fix`: `{id, kind: shift_emi | card_minimum |
  defer_bill | use_savings | bridge_loan, title, detail, cost (null: unknown, ask the lender), cost_known, relief,
  data, lender}`, ranked by cost, unknown costs last. Costs (`config/rules/forecast.yaml`): moving an EMI costs the
  lender's fee only when one is configured (none is); the card minimum costs one month at 3.5% on what is carried
  (minimum due 5%); deferring a flexible bill (SIP, utilities, subscriptions, insurance, a transfer to yourself) and
  using savings above ₹25,000 are free; the bridge loan is the cheapest eligible personal loan in
  `config/rules/lenders.yaml` for the shortfall over 6 months, at its highest published rate and fee. Plans
  (`{fix_ids, cost, cost_known, uses_loan, lowest_balance, summary}`) are the cheapest subsets that keep the balance
  at or above 0 on every day when re-projected; a bridge loan is a plan on its own. 422 for a delay above 20 or an
  unknown id.
- `GET /net-worth` → `{as_of, total_assets, total_liabilities, net_worth, liquid, market_value, market_invested,
  market_gain, allocation: [{asset_class, label, value, invested, count, share}], assets: [{asset_class, name,
  institution, masked_ref, value, cost, valued_on, details, fact_key}], liabilities: [{kind, lender, account_id,
  outstanding, emi}] | null, liabilities_source, needs, not_covered, trend: null, trend_note, facts}`. Asset classes:
  `savings` (bank balances), `fixed_deposits`, `mutual_funds`, `stocks`, `gold` (gold funds). Liquid money is bank
  balances plus fixed deposits. Liabilities come from the credit report only under a credit consent whose `used_by`
  includes `net_worth_liabilities`; without it `total_liabilities` and `net_worth` are null and `needs` is
  `["credit_report"]`. No trend: the AA shares today's values only.
- `POST /credit/consent` `{agree: true}` → 201, the credit view (status `no_record` when the bureau has no history).
  `DELETE /credit/consent` → `{revoked, consent, deleted: {reports}}`, 404 without an active consent.
  `GET /credit` → `{model: "saathi-credit-v1", label: "Saathi's estimate, not your bureau score", disclaimer, scale:
  {min: 300, max: 900}, rules_source, consent, status: "ok" | "no_record", score, band (excellent | good | fair |
  needs_work | poor), band_label, utilisation, factors: [{id, label, value, points, max_points, status, detail, tip,
  measure}], report: {id, report_id, bureau, provider, synthetic, as_of, fetched_at, accounts, payment_history,
  enquiries_6m, new_accounts_6m}, simulations: [{scenario, label}], facts}`; 403 `{needs_consent: "credit_report",
  consent: {title, text, used_by}}` without consent; 503 in production (no bureau yet). Factors and points
  (`config/rules/credit.yaml`): payment history 210, card use 180, credit age 90, credit mix 60, new credit 60.
  A report older than 30 days is fetched again on read.
- `POST /credit/simulate` `{scenario: pay_card_to_10 | take_small_loan | miss_one_emi | close_oldest_card}` →
  `{scenario, label, before: {score, band, band_label}, after: {score, band, band_label, factors}, change,
  changed_factors, report_id, facts, ...header}`. The stored report is never changed.

**In chat** (intents `what_if`, `net_worth`, `credit`; `cashflow` spending phrases):
- A `cashflow` message about spending (`spending_summary` in `config/rules/intents.yaml`: "how much did I spend",
  "where does my money go", "kharcha", "खर्च") gets the month's income, spending and savings, the change, the health
  score and the number of tips, with card `{type: "insights", data: {month, month_label, complete, income, spending,
  invested, savings, savings_rate, categories (top 5), month_over_month, upcoming (first 3), debt, emergency_fund,
  health, tips}}` and the action `{route: "insights", params: {month}}`. Without the insights consent:
  `{route: "consents", params: {template: "insights"}}`. Balance questions keep the cash-flow card.
- `net_worth` ("net worth", "how much am I worth", "meri savings kitni", "मेरी बचत कितनी"): card `{type:
  "net_worth", data: {as_of, total_assets, total_liabilities, net_worth, liquid, allocation, needs, liabilities,
  not_covered}}`, action `{route: "net_worth"}`; without the credit consent the reply counts assets only and adds
  `{route: "credit", params: {needs_consent: "credit_report"}}`. Without the net-worth consent: `{route:
  "consents", params: {template: "net_worth"}}`.
- `credit` ("credit score", "CIBIL", "सिबिल"): the estimate with its band on the 300-900 scale, said to be Saathi's
  estimate and not a bureau score, and the weakest factor; card `{type: "credit", data: {score, band, band_label,
  label, model, disclaimer, scale, simulations, factors, report: {report_id, bureau, as_of, synthetic}}}`, action
  `{route: "credit"}`. Without consent: `{route: "credit", params: {needs_consent: "credit_report"}}`.
- `what_if` ("what if my salary is late by 5 days", "salary 6 din late ho gayi to", "अगर सैलरी 10 दिन देर से आई तो"):
  Saathi asks for the number of days if it's missing (a slot, so "10" answers it), refuses more than 20, then gives
  the shortfall and the cheapest plan's cost, with card `{type: "what_if", data: {salary_delay_days, payday,
  usual_payday, shortfall, without_what_if, cheapest_plan, cheapest_plan_without_loan, fixes (first 4), days: [{date,
  balance}]}}` and the action `{route: "what_if", params: {salary_delay_days}}`. Without the what-if consent:
  `{route: "consents", params: {template: "what_if"}}`.

### FinSaathi Coach: guardrails, statement uploads and learned categories (C0, C1, C4)

**Guardrails (C0).** `config/coach/policy.yaml`: Saathi explains and models; it never names a security, fund,
scheme, ticker or ISIN to buy or sell, and never times the market. `core/assistant/guard.py` `find_securities` checks
every LLM text a user sees (general chat answers, appeal drafts): ISINs, exchange tickers, Title Case fund/scheme
names, AMC/issuer names next to an investment word, scheme options ("Direct Growth", IDCW), buy/sell instructions and
market timing. A general answer (or question) that trips it gets the `investment_advice` template instead; an appeal
draft falls back to its deterministic template. Intent `investment_advice` (priority 67, above `net_worth`, `goal`
and `afford`; "which fund should I buy", "kaunsa mutual fund", "कौन सा शेयर", "कोणता फंड") answers with how equity,
debt, gold and cash differ, no numbers, and the action `{route: "goals", label: "Try a what-if for a goal"}`.

**Purpose mapping for statement uploads (C1).** Each upload is the user's own data under its own `user_consents`
record (purpose `statement_import`, the words agreed to in `config/ingest/imports.yaml`). Uploads never widen an AA
consent: AA data stays under its template's `used_by`, and uploads add to a feature only when their consent lists the
feature's purpose.

| Feature | AA data read under | Statement uploads read under (`statement_import.used_by`) |
|---|---|---|
| Transaction list, category fixes (`GET /transactions`) | templates listing `spending_insights` (`insights`) | `transactions_view` |
| Insights (`aa.fetch_insights_data`) | `spending_insights` | `spending_insights` |
| What-ifs (`aa.fetch_what_if_data`) | `cashflow_what_if` | `cashflow_what_if` |
| Net worth, affordability, EMI predictor, alerts, readiness, money owed, Scam SOS | their own templates | not used |

The insights and what-if gateway tools (`accepts_statement_imports`) run on uploads alone when there is no AA
consent; the audit entry carries the upload consent's id. `core/signals/context.py` `load_finance` adds an upload's
account and transactions only when its consent is active and lists the purpose. Deleting an upload deletes its
transactions and file and marks its consent revoked.

- `POST /imports` (multipart `file`, `agree=true`, optional `profile`) → 201 `{id, kind: "csv", status:
  completed | needs_review | failed, original_name, content_type, size_bytes, sha256, profile, bank, masked_account,
  account_id, imported_at, period: {from, to}, rows: {parsed, added, duplicate, unreadable}, totals: {debit, credit},
  closing_balance, consent: {id, purpose, used_by, text_version, granted_at, revoked_at}, unreadable_rows: [{row,
  reason, text}], consent_text, facts}`. 413 over 10 MB; 415 for PDF, Excel, images or binary (PDF is C2, SMS C3);
  422 without `agree` (with `consent`), for an empty file or when no header row with a date and amounts is found.
  Profiles (`config/ingest/csv_profiles.yaml`, column names `TODO(verify)`): `sbi`, `hdfc`, `icici`, `axis`,
  `kotak`, `generic`, detected from the header row. Rows become transactions with `source: "statement_csv"`,
  `source_ref: "imports/<id>#row=<n>"`, `observed_at` the upload time, in an account per (bank, last four digits)
  with `source: "statement"`. A row already held for that account (same date ±1 day, type, amount and normalised
  narration; one-to-one) is a duplicate.
- `GET /imports` → `{imports: [summary], consent: {purpose, title, text, used_by}, limits: {max_bytes, kinds},
  profiles: [{id, bank}]}`. `GET /imports/{id}` → the summary plus `unreadable_rows`, `consent_text` and `facts`.
  `DELETE /imports/{id}` → `{id, deleted: {transactions, file, account?, restored_from_other_uploads?}}` (rows another
  upload skipped as duplicates of this one are added back from that upload's file).

**Learned categories (C4).** `category_source` is `rules`, `fallback`, `llm`, `user` (fixed by hand) or `learned` (a
rule set it, `category_rule_id`). The user's rules run before `config/rules/categories.yaml` for uploads and AA
fetches; a hand fix is never overridden.
- `GET /transactions?from=&to=&category=&q=&import_id=&page=&page_size=` (≤ 200) → `{items: [{id, date, amount,
  type, mode, narration, counterparty, category, category_label: {en, hi, mr}, category_source, category_rule_id,
  is_recurring, account: {id, bank, masked_number, source: aa | statement}, import_id, source, source_ref,
  observed_at}], page, page_size, total, has_more}`, newest first.
- `GET /transactions/{id}/similar?category=&amount_min=&amount_max=` → `{transaction_id, category, rule:
  {match_kind: upi_handle | counterparty, match_value, txn_type, amount_min, amount_max}, count, would_change,
  kept_user_fixes, sample: [transaction] (≤ 5)}`. Nothing changes.
- `PATCH /transactions/{id}` `{category, apply_to: "this" | "similar", amount_min?, amount_max?}` → `{transaction,
  rule | null, updated (in the list), updated_all_copies (every copy of AA data too)}`. Categories are 2-40
  lower-case letters, digits or `_`; new ones become the user's own. A newer rule for the same match replaces the
  older one. Audited: `transaction.category_changed`, `category_rule.created | replaced | applied`.
- `GET /categories` → `[{id, label: {en, hi, mr}, source: system | user}]`. `GET /category-rules` → `[{id, match_kind,
  match_value, txn_type, amount_min, amount_max, category, category_label, created_from_txn, hits, transactions_now,
  created_at, disabled_at}]`. `DELETE /category-rules/{id}` → `{deleted, reverted, rule}`: the rule is disabled and
  only the transactions it set are categorised again (`category_rule.deleted`).
- Export (`GET /me/export`) adds `statement_imports` and `category_rules`; account deletion deletes upload files and
  reports `imports_deleted` and `category_rules_deleted`.

### FinSaathi Coach: off-plan nudges, the monthly review and the guardrail red team (C8, C9, C10)

**Off-plan nudges (C8).** `core/signals/drift.py`, thresholds and the nudge policy in `config/rules/budget.yaml`
(`drift`, `nudges`), text in `config/coach/nudges.yaml`. Per planned category: pace = plan x day / days in month,
projected = spent x days / day; off plan from day 8 at 120% of pace, a projected overspend of ₹1,000, or a goal
pushed back a month (the overspend as a one-off next month, `core/decision/scenarios.py`). The daily job raises:
- `budget_drift` `{data: {kind, category, reasons, as_of, spent, plan, pace, pace_pct, projected, projected_over,
  modelled_over, goal_effect: {goal_id, name, delta_months, baseline_completion, scenario_completion} | null,
  option: {category, pct, saving, goal_id, goal_delta_months, route: "plan", params: {scenarios, allocate_to?}, label,
  labels} | null, suggestions, text: {en, hi, mr: {title, body}}, facts, rules}}`;
- `goal_slip` (same data): several categories together push a goal back and no category nudge names it.
Policy: one nudge per category or goal in 7 days (kept in `nudge_log`, migration 0015, in export and deletion as
`nudges` / `nudges_deleted`), none between 21:00 and 08:00 IST, at most 3 new a run; severity high / medium / low.
Push notifications are not built (FCM, `TODO(verify)`); nudges are in-app alerts.

**Monthly review (C9).** `core/review/monthly.py`, text in `config/coach/review.yaml`.
- `GET /reviews` → `{as_of, months: [{month: "YYYY-MM", label: {en, hi, mr}}], needs}`: months that have ended and
  hold data, newest first (up to 12).
- `GET /reviews/{yyyy-mm}?lang=en|hi|mr` → `{month, label, as_of, from, to, data_source, summary: {income, spending,
  savings, transactions}, categories: [{category, label, spent, spent_variable, spent_fixed, plan, plan_budget,
  plan_fixed, difference, status: over | under | on_plan | not_planned}], planned: {spent, plan}, changes:
  {previous_month, items: [{category, label, now, then, delta, direction}] (top 3)}, subscriptions: {has_data, added,
  price_changed, unused}, goals: [{id, name, type, target_amount, current_savings, target_date, progress_pct,
  remaining, required_monthly, expected_completion, on_track, month_delta_months}], emergency_fund: {months,
  target_months, liquid, essential_monthly}, health: {score, max, band, previous_score, change}, wins: [{category,
  label, under}], suggested_scenario: {category, pct, saving, label, labels, scenarios, route: "plan", params, goals}
  | null, narration: {language, text, texts: {en, hi, mr}, narrated_by: template | <provider>, rejected},
  disclosure: {en, hi, mr}, rules, facts}`. 404 for a month that hasn't ended or has no data; 422 for a bad month.
  The narration is composed from the facts; an LLM (task `review_narration`) may rephrase the user's language and is
  kept only if `check_rephrased` passes (no number outside the facts, no link, no named security). Read aloud with
  `POST /speech/speak` and `narration.text`.
- `GET /reviews/{yyyy-mm}/print?lang=` → one self-contained HTML page (no scripts or outside assets; its own
  `Content-Security-Policy` with the style's SHA-256) for the browser's Print / Save as PDF.
- Alert `monthly_review_ready` on the 1st `{data: {month, income, spending, route: "reviews", params: {month},
  suggestions, text, facts}}`.

**Guardrails and launch checks (C10).** The disclosure in `config/coach/policy.yaml` (`TODO(verify)` the SEBI
wording) is `disclosure` on reviews, planner results (`POST /plan/simulate`, `/plan/goals/{id}/on-track`), and chat
messages for investment answers and scenarios (`MessageOut.disclosure`, only on those messages). The red-team suite
(`tests/unit/test_coach_guardrails.py`) covers chat, nudges, review narration and the planner in English, Hinglish,
Hindi and Marathi. Launch checks: a 12-month PDF imports in under 10 s, uploads over 10 MB are refused, deleting
uploads removes everything read from them, and `scripts/coach_demo_run.py` plays the Priya story offline
(`POST /dev/seed/priya?stage=none|start|mid_month|month_end`, sign-in `+910000000301` / `123456`).

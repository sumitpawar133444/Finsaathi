# Changelog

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

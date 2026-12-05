# Saathi 2.0 website

The public site (landing, privacy) and the signed-in web app on the 2.0 API (`services/saathi_api`). It covers the
same journeys as the mobile app:

- Home with the crisis readiness score;
- Money SOS with a live plan and approval;
- alerts with evidence;
- cases with a live timeline;
- Family Circle;
- the consent dashboard;
- Recover (appeals and money owed);
- the emergency vault;
- cashless hospitals;
- Scam SOS;
- settings, data export and account deletion.

React 19, TypeScript, Tailwind 4, React Router, TanStack Query, Vitest. English, Hindi and Marathi.

## Run it

```bash
make api            # the 2.0 API on :8200 (another terminal)
make website        # or: npm run website:dev  ->  http://localhost:5180
```

Demo tools (load the Rahul data, jump the fixture clock, run today's checks) show in `vite dev`. Sign in as Rahul
(`00000 00101`) or Baba (`00000 00102`) with code `123456`. `npm run website:test` runs typecheck and tests.

## How it talks to the API

- **Same origin, no CORS.** The site calls `/api/...`. The Vite dev server and the production nginx image proxy it to
  the API, WebSockets included.
- **Tokens never touch storage.** Every request sends `X-Saathi-Client: web`. The access token lives only in memory.
  The refresh token is an HttpOnly, SameSite=Strict cookie that the page cannot read, and the API accepts it only
  together with that header. A reload restores the session through `POST /auth/refresh`.
- **No session call for visitors.** Next to the refresh cookie, the API sets `saathi_session=1`: a readable cookie
  that holds no secret and only says a session exists. Without it the site doesn't call `/auth/refresh`, so first-time
  visitors get no 401 in the console. Signing out, or a refused refresh, clears both cookies.
- **Live timeline.** `WS /ws/cases/{id}` gets the access token as a subprotocol (`saathi.bearer, <token>`), never in
  the URL.
- **Approvals are honest.** The web confirms each write in a dialog that lists exactly what will happen, and records
  the method as `tap`. It never claims a biometric check it did not make.
- **Account Aggregator consent.** The AA screen opens in a new tab with no handle back to Saathi. The return link must
  be on `SAATHI_WEB_ORIGINS`, and the page polls until the consent is approved.
- **Money stays exact.** Amounts are the server's decimal strings, only regrouped for display (`src/lib/format.ts`).
  Every figure shows its source.

## Design system

`src/ds/` implements `docs/Design/SAATHI_DESIGN_SYSTEM.md` (v2):

- **Tokens:** in `src/ds/tokens.css`, including colour, the Anek and Inter type scale with the `wdth-*` width utilities, radii, elevation, breakpoints and motion. The website's dark-mode surfaces apply under `.site-theme`.
- **Components:** every v1 and v2 component in §10, exported from `src/ds/index.ts`.
- **Gallery:** in `vite dev`, `/design` shows all of them. Production builds don't include it.
- **Usage:** screens should use these tokens and components rather than literal colours. The older names in `styles.css` (`navy`, `card`, `muted`, …) remain only until screens move to v2.

## Signed-in shell

`src/components/layout/AppShell.tsx` is built from `web/shell-first-run` and design system §9.

- **Sidebar:** Money SOS, Home, Cases, Alerts, Family, Money back, then the Account group (Data and consents,
  Settings, Help). At 1200px and below it collapses to a 72px icon rail. At 768px and below it becomes a bottom tab bar
  (Home, Alerts, Family, Money back) with a floating SOS button.
- **Top bar:**
  - the breadcrumb;
  - search ("Search or jump to…", or Ctrl K / ⌘ K) over pages, cases and actions;
  - the acting-for switcher;
  - language;
  - the bell, which opens a drawer of alerts;
  - the profile menu.
- **Acting for** someone in your Family Circle:
  - preselects them for Money SOS and new appeals;
  - narrows Cases to their cases;
  - shows a night bar across the app;
  - shows a night pill on their case pages.

  There is no API for reading another person's alerts or readiness, so Home keeps showing yours. The API checks the
  family scope on every call made for them.
- **Idle sign-out:** after 15 minutes with no activity in any tab, the app signs out and says why. Change the timeout
  with `VITE_SAATHI_IDLE_MINUTES`.
- **Saathi chat** (`/app/assistant`, `/app/assistant/:id`): every Money SOS button (sidebar, tab bar, Home, search)
  opens it. Saathi answers any money worry (`/assistant/*`, docs/V1_TO_V2_PARITY.md §7) and hands over to the screen
  that handles it: a hospital emergency opens the hospital Money SOS (`/app/sos?text=…`, prefilled). Each reply's
  figures come with their sources. A goal opens the add-goal form filled in (`/app/goals?new=1&name=…`); "See all
  options" and "Compare loans" open the pages below filled in, and the `afford` and `loan_compare` cards show the
  verdict and the top three lenders. Routes map to pages in `src/pages/app/assistantRoutes.ts`. Past
  conversations are in a side panel (a drawer at 900px and below).
- **Goals** (`/app/goals`, `/goals/*`): add, edit, pause, complete and delete savings goals. Progress, what's left,
  the monthly need, the expected finish and on-track all come from the API, each with its source; the page adds
  nothing up. The API's 422 errors show next to the field they're about.
- **Compare loans** (`/app/loans?category=&amount=&tenure_months=`, `GET /loans/compare`, `GET /lenders`): every
  lender's product for a category in the API's order (worst-case total cost; never re-sorted, never by commission),
  as a table, or cards at 767px and below. Each row has its rate, EMI, total-cost and fee ranges, the highest APR,
  the date it was checked, its sources and a "Visit lender" link (new tab, `rel="noopener noreferrer"`). Lenders that
  can't lend the amount or length are folded away with the reason.
- **Can I afford it?** (`/app/afford?item=&price=&category=`, `POST /afford`): the verdict, the recommended plan,
  every scenario (cash, saving up, loans at the highest published rate), the goal it delays, the top lenders and
  every figure's source. Account data is used only under the `affordability` consent; without it the user types
  income and spending, and "Use my bank data instead" opens `/app/consents?template=affordability`, which
  highlights that consent.
- **Help** (`/app/help`) has the support contacts and the tools that aren't in the sidebar: Scam SOS, cashless
  hospitals and the emergency vault. They're also in search.
- **Home:**
  - **First run:** shown until accounts are linked and family is added, or until the user hides setup. It has the
    setup checklist, the readiness empty state and "Money SOS works right away".
  - **Returning (the v1 dashboard):** readiness, the live case, money back, what needs attention, cash flow for the
    next 14 days (from `GET /cashflow`, with its sources), your top two goals, family, data sharing and recent activity. Every amount is
    the API's own; the page adds nothing up.
- **Case page** (`web/case`): the timeline, the plan and "Where these numbers come from" side by side above 1200px,
  with "Approve this plan" in the header. The ledger's superscripts point to the numbered sources on the right. On
  smaller screens the plan comes first and the approve bar sits under the options.
- **Keyboard:** the first Tab on any page reaches "Skip to content". After moving to another page, focus goes to
  the page content. The search palette and the notifications drawer keep focus inside while open, close on Esc and
  return focus to the button that opened them.

## Log in

`/login` is `src/pages/public/Login.tsx`, built from `web/login` and `web/otp` in
`docs/Design/saathi-auth-and-onboarding.html`. The old `/signin` address redirects there.

- **Steps.** The visitor enters a phone number, then the six-digit code. Pasting or SMS autofill fills every box, and
  the code is sent on the sixth digit. New users then add a name and city.
- **Rules come from the API.** The page only puts them into words:
  - a wrong code turns the boxes red;
  - the fifth wrong code in a row locks the number for 10 minutes, and asking for a new code doesn't get around it;
  - the resend countdown length comes from the API.

  The limits are in `config/rules/auth.yaml`.
- **Where people land.** New users go to `/app`. Returning users go back to the page they came from (`?next=`, only
  `/app` paths are accepted), otherwise `/app`.
- **Below 900px,** the brand panel becomes a 200px header and the form fills the screen.

## Landing page

`/` is `src/pages/public/Landing.tsx`, built from `docs/Design/saathi-landing.html`.

- **Works without JavaScript.** `npm run build` prerenders `/` and `/login` in English into `dist/index.html` and
  `dist/login.html` (`src/prerender/entry.tsx` and `scripts/prerender.mjs`). The browser then hydrates them and
  switches to the visitor's language. Every other path gets `dist/app.html`, an empty shell. nginx tries
  `<path>.html` before falling back to `app.html`.
- **Fonts are self-hosted subsets.** `scripts/subset_fonts.py` cuts the mobile app's variable fonts down to the axes
  and characters the site uses (`src/assets/fonts/`, with their OFL licences): Anek Latin and Inter for Latin and ₹
  (about 104 kB together), and Anek Devanagari, which downloads only when Hindi or Marathi text is on the page. Run it
  again (`pip install "fonttools[woff]"`) if the mobile fonts change.
- **Checking a production build.** `npm run serve:dist` serves `dist/` the way nginx does, gzipped, on port 5182 and
  proxies `/api` to port 8200. Use it for Lighthouse: on a mobile run `/` scores 94 for performance and 100 for
  accessibility, and `/login` scores 93 and 100.
- **Light.** Only the landing page and the English strings load up front: about 45 kB gzipped beyond React, React DOM
  and React Router, against the 60 kB budget in §11. Hindi and Marathi load when chosen, and every other page loads
  on first visit.
- **Metadata.** The title, description, Open Graph and Twitter tags are in `index.html`. Set `VITE_SITE_URL` (the
  public origin) at build time: it makes the canonical and `og:image` URLs absolute and adds a `sitemap.xml`.
  `robots.txt` is written by the build.
- **Open Graph image.** `public/og.png` (1200×630) is rendered from `og/og-image.html`. After editing that file, run
  `npm run og-image`; it needs a local Chrome or Edge, or set `CHROME_PATH`.

## Strings

`src/i18n/messages.ts` uses the mobile app's ARB files (`apps/mobile/lib/l10n`) as the base, so both apps use the
same words. `web_en.json`, `web_hi.json` and `web_mr.json` add the website's own strings. Tests fail if a key used
in code is missing, or if Hindi or Marathi lacks a key or a placeholder.

## Production

```bash
make docker-website   # docker build -f apps/website/Dockerfile -t saathi-website .
docker run -p 8300:8080 -e SAATHI_API_UPSTREAM=http://saathi-api:8200 saathi-website
```

The image runs nginx as a non-root user. It serves the build with a strict Content-Security-Policy (no inline
scripts, no third-party origins; voice is Gemini Live, played through Web Audio, so there is no `media-src`
exception), `X-Frame-Options: DENY`, no-referrer, and caches hashed assets for a year. It proxies `/api` to the API.

Build arguments:

- `VITE_SITE_URL` is the public origin, used for link previews and the sitemap.
- `VITE_SAATHI_ANDROID_URL` and `VITE_SAATHI_IOS_URL` are the store listings. Until they are set, the download
  buttons point to the page's download section.
- `VITE_SAATHI_HELPLINE` and `VITE_SAATHI_GRIEVANCE_EMAIL` are shown in the app.
- Leave `VITE_SAATHI_DEMO_TOOLS` unset for production.

Put TLS in front of the image, and add the public origin to the API's `SAATHI_WEB_ORIGINS`.

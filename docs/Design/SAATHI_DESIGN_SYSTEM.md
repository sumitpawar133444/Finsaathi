# Paytm Saathi — Design System and UI Spec (v2)

**What's new in v2:** a marketing **landing page** (website), full **site navigation**, **log in and onboarding** for web and mobile, and a more complete **signed-in app shell**. Everything from v1 (tokens, components, app screens) still applies.

## Reference files

Put all four files in `docs/design/` in the repo.

| File | What it shows |
|---|---|
| `saathi-landing.html` | The public website, fully working: header, mobile menu, animated hero demo, scroll story, FAQ, footer. Open it in a browser and resize to see the mobile layout. |
| `saathi-auth-and-onboarding.html` | Web log in and OTP, signed-in app shell (first run, with profile menu open), and five mobile welcome/setup screens. |
| `saathi-ui-design.html` | v1 app screens: 8 mobile, 2 web (dashboard, case view). |
| `SAATHI_DESIGN_SYSTEM.md` | This document. |

Every screen has a `data-screen` attribute (for example `web/login`, `mobile/welcome`). Match screens by that name.

---

## 0. Instructions for the AI coding agent

1. The HTML files are the pixel and behaviour reference. Port their structure, copy and interactions faithfully; don't redesign.
2. Order of work: tokens → components → landing page → auth → app shell → mobile onboarding → QA (Section 12 prompts). If tokens and components already exist from v1, reuse them and only add what's missing.
3. Never hard-code colours, fonts or radii in screens. Use tokens.
4. Keep existing business logic and API calls. This is UI work.
5. Copy in the references is final. Add it to the `en` localisation files with `hi` and `mr` translations.
6. No external animation or UI libraries are required. If you add one on web, it must be small (for example Framer Motion) and the page must still work with JavaScript disabled (content visible, no animation).

---

## 1. Design idea

**Calm on an ordinary evening, steady at 2 AM.**

- **Day palette** (light paper) for everyday app screens and most of the website.
- **Night palette** (deep navy) for emergencies in the app (SOS, plan), and on the website for the hero, the final call to action and the mobile menu — the moments that show the emergency or ask for commitment.
- **The signature element is the SOS control** (night card, red mic). On the website, the hero phone plays the SOS moment: voice → checks → plan.
- **Plans are ledgers with numbered sources**, never chat bubbles.
- **Restraint everywhere else:** hairline borders, no decorative gradients on cards, one primary button per view.

---

## 2. Colour tokens

| Token | Hex | Use |
|---|---|---|
| `night` | `#06132E` | Emergency screens, website hero and final CTA, web sidebar, SOS control |
| `night2` | `#0E2552` | Raised surfaces on night |
| `ink` | `#0A1F44` | Primary text, primary buttons, dark summary cards, "For business" band |
| `cyan` | `#00B8F0` | Brand accent: logo tile, primary button on night, waveform, focus ring |
| `cyanInk` | `#0070C0` | Links and accents on light backgrounds |
| `cyanWash` | `#E5F6FD` | Info backgrounds, Family section band on the website |
| `paper` | `#F5F7FA` | Page background (day) |
| `surface` | `#FFFFFF` | Cards, panels, sheets, footer |
| `mist` | `#E3E9F1` | Borders, dividers |
| `slate` / `slate2` | `#5B6B82` / `#8A97AB` | Secondary / tertiary text |
| `amber`, `amberInk`, `amberWash` | `#F59E0B`, `#8A5300`, `#FEF4E2` | Attention, the real gap |
| `green`, `greenInk`, `greenWash` | `#12A150`, `#0B6E37`, `#E4F5EA` | Covered, done, recommended |
| `red`, `redInk`, `redWash` | `#E5484D`, `#B4232A`, `#FDECEC` | SOS and fraud only; destructive actions |

Text on night: `#EAF1FB` primary, `#B9CAE3` body, `#9FB2D1` secondary.

**Website dark mode:** light sections switch to `bg #08122A`, `surface #0E1D3D`, `text #E8EEF7`, `muted #9AA8BF`, `line #1E2D4D` under `prefers-color-scheme: dark`. Night sections stay the same. (The app's dark mode is out of scope for now.)

---

## 3. Typography

| Role | Family | Notes |
|---|---|---|
| Display | **Anek Latin** (variable) | Width axis 80–92. Matching **Anek Devanagari** for Hindi and Marathi. |
| UI and body | **Inter** | Tabular figures for every amount. |

Self-host / bundle all fonts; preload the display font on the website.

**Website scale:** hero headline `clamp(54px, 7vw, 96px)`, line height 0.92, width 84, weight 700 · section headings `clamp(38px, 4.6vw, 64px)`, line height 0.98 · step headings `clamp(32px, 3.4vw, 48px)` · intro paragraphs 19px / 1.55 · body 16–18px · nav 15px / 550.

**App scale (mobile):** `displayL` 30/32 · `displayM` 28/30 · `amountXL` 40–42 · `transcript` 25/31 · `titleM` 15–16/650 · `body` 14.5/1.5 · `label` 13/500 · `caption` 11.5–12 · `button` 16/600.

**App scale (web):** page title 34–36 · panel title 16/650 · body 14–14.5 · label 13.5 · ledger total 48.

Sentence case everywhere. No all-caps labels. Hindi/Marathi lines get +10% line height.

---

## 4. Spacing, radii, elevation, icons, breakpoints

- **Spacing:** 4-point grid. Website container `min(1200px, 100% − 48px)`; section padding 120px desktop, 88px tablet/mobile. App side padding 20 (mobile), 32 (web).
- **Radii (hierarchy):** phone sheet 28 · SOS control 26 · large showcase cards 24 · cards/panels 16–18 · buttons 14 (website), 16 (app) · inputs 14 · icon tiles 12 · pills fully rounded.
- **Elevation:** cards use a 1px border, no shadow. Shadows only on phone mockups, the Family card on the website, and floating menus.
- **Icons:** Lucide, 1.8px stroke, 20px default.
- **Website breakpoints:** `≤1080px` tighter nav and story columns · `≤900px` hamburger menu, single-column hero, scroll story becomes inline screens · `≤560px` single-column trust strip, business grid and footer adjustments.
- **Touch targets:** ≥44px web, ≥48dp mobile.

---

## 5. Website: site map and navigation

### Routes
| Route | Page | Source |
|---|---|---|
| `/` | Landing page | `saathi-landing.html` |
| `/login` | Log in (phone → OTP) | `web/login`, `web/otp` |
| `/app` | Signed-in app (dashboard or first-run checklist) | `web/shell-first-run`, v1 `web/dashboard` |
| `/app/cases/:id` | Case view | v1 `web/case` |
| `/business` | Contact form for partners (simple form, same styles) | — |
| `/privacy`, `/terms`, `/consent-policy`, `/grievance` | Legal pages (long-form text layout) | — |

Landing-page anchors: `#how`, `#family`, `#security`, `#business`, `#faq`, `#get` (plain `#name` only).

### Header (all public pages)
- Fixed, 72px tall, respects the top safe area.
- **Over the hero:** transparent with white text. **After 24px of scroll:** surface colour at 88% with a 14px blur and a 1px bottom line, text switches to `text`.
- Left: logo (cyan tile + "Saathi by Paytm"). Centre-left: How it works · Families · Security · For business · FAQ. Right: "Log in" text link and cyan "Get the app" button.
- **≤900px:** links and buttons collapse into a menu button (44×44). The menu opens a full-screen **night** sheet: large display-font links (34px), then "Get the app" and "Log in" buttons at the bottom. It traps focus, closes on Esc, on link tap and with the close button, and locks page scroll while open.

### Footer
Logo, one-line description, language switcher (English / हिंदी / मराठी, pill toggle), four link columns (Product, Business, Help, Legal — including **Grievance officer** and **Report fraud**), and a legal line: "© 2026 Swamit Labs. All rights reserved." · "Loans and insurance are provided by regulated partners."

---

## 6. Landing page, section by section

| # | Section | Background | Layout and content | Behaviour |
|---|---|---|---|---|
| 1 | **Hero** | night, soft cyan radial glow top-right | Left: award badge, two-line headline "Life happened? / Tell Saathi.", lead paragraph (first sentence bold white), buttons "Get the app" (cyan) and "See how it works" (ghost), meta line. Right: phone running the demo. | Page-load sequence (once): badge, headline lines, lead, buttons rise 18px and fade in, staggered 50–500ms. Phone demo loops (§7). |
| 2 | **Trust strip** | night, top hairline | Four short promises with cyan icons (Account Aggregator consent, no money moves without approval, every number has a source, no commission in ranking). | Static. 4 columns → 2 → 1. |
| 3 | **Problem** | paper | Heading "Every money emergency has three chapters. Most apps show up for one." + intro. Three chapters (1. Before, 2. During, 3. After) under a 2px rule, each with a fact card (~4%, ~39%, 71%) and its source. | Static. Numbering is used because the chapters are a sequence. |
| 4 | **How it works** (`#how`) | paper | Heading "One companion, before, during and after." Left: four steps (Prepare, Detect, Respond, Recover), each ~78vh tall with heading, paragraph, two checks. Right: a sticky phone. | As each step reaches the middle of the viewport it becomes fully opaque (others 35%) and the phone cross-fades to that step's screen (450ms). **≤900px:** no sticky phone; each step shows its own screen inline under the text. |
| 5 | **Proof** (`#proof`) | surface with top/bottom hairlines | Left: "Every rupee shows where it came from." Right: large ledger (₹1,60,000 − ₹1,10,000 − ₹20,000 = ₹30,000) with numbered markers, and three source cards. | Hover or focus a ledger line, marker or source card → the matching line gets a wash background and the matching source card lifts 2px with a cyan border. |
| 6 | **Families** (`#family`) | cyanWash band | Left: "Help your parents without asking for their passwords." + three-item list. Right: Baba's Family Circle card (allowed actions, the "never" rule with a lock). | Static. |
| 7 | **Security** (`#security`) | paper | Left: consent card with three working switches. Right: "Your data, your switch." + three promises. | Switches toggle (demo only). |
| 8 | **For business** (`#business`) | ink | Heading + intro, four columns (Insurers, Lenders, Employers, Hospitals), "Talk to our team". | Static. |
| 9 | **FAQ** (`#faq`) | paper | Six questions as native disclosure elements; first one open. | Chevron rotates on open. |
| 10 | **Final CTA** (`#get`) | night | "Next time life happens, you'll know what to do." + three buttons (Android, iPhone, web). | Static. |
| 11 | **Footer** | surface | See §5. | Language toggle. |

**Copy rules for the website:** plain, specific, no hype words ("revolutionary", "seamless"). Every statistic shows its source under it. Don't show partner or bank logos unless there is a signed agreement. Use generic "Download for Android / iPhone" buttons until the apps are published; then switch to the official store badges following each store's badge guidelines.

---

## 7. Motion system

| Moment | Where | Spec |
|---|---|---|
| Hero entrance | Website | Elements rise 18px and fade in over 900ms, ease `cubic-bezier(.2,.7,.2,1)`, staggered 50 → 500ms. Once per page load. |
| Hero phone demo | Website | Loop: transcript types at ~38ms per character → 600ms pause → three checks appear 420ms apart → plan sheet slides up (700ms) → ledger lines appear 260ms apart → real gap counts down from ₹1,60,000 to ₹30,000 (900ms, ease-out) → recommendation and Approve fade in → hold 5.2s → restart. |
| Header state | Website | Background, colour and hairline transition 250ms when crossing 24px scroll. |
| Scroll story | Website | Step opacity 35% → 100% and phone screen cross-fade 450ms, driven by the step crossing the viewport's middle band. |
| Ledger highlight | Website | 200ms background/border transition on hover or focus. |
| SOS listening orb | App | Two rings breathe (scale 1 → 1.06, 2.4s loop) while recording. |
| Plan ready | App | Ledger lines stagger in (120ms) and the real gap counts up once. |

**Reduced motion:** no entrance animation, no loops, no count-ups; the hero phone shows the finished plan; smooth scrolling is off. Everything else in the UI moves only in response to the user.

---

## 8. Log in and onboarding

### Web log in (`/login`)
- Split screen. **Left (night):** logo, "Welcome back." (display 76px), one sentence, three promises with cyan icons. **Right:** a 420px form.
- **Step 1, phone:** "Log in to Saathi", helper "We'll send a 6-digit code to your mobile number.", phone field with fixed `+91` prefix, "Send code" (ink), divider "or", "Continue with Paytm" (ghost; only if Paytm login is available to you — otherwise hide), terms line. Logging in creates the account for new users.
- **Step 2, code:** "Change number" back button, "Enter the code", six boxes (auto-advance, backspace goes back, paste fills all), "Resend code in 0:24" countdown, "Verify and continue", safety note "Never share this code. Saathi will never call you to ask for it."
- **Errors:** wrong code → boxes turn red-bordered, message "That code didn't match. Check the SMS and try again." After 5 tries → "Too many attempts. Try again in 10 minutes."
- **After verify:** new user → `/app` first-run checklist. Returning user → `/app` dashboard (or the page they came from).
- **≤900px:** left panel becomes a 200px night header with logo and "Welcome back."; the form fills the screen.

### Mobile onboarding (Flutter)
| `data-screen` | Content |
|---|---|
| `mobile/welcome` | Night. Logo, glowing SOS orb, "Life happened? Tell Saathi.", one line, "Get started" (cyan) and "I already have an account" (ghost). |
| `mobile/language` | Progress dashes (1 of 4). "Which language should Saathi speak?" Options with native script first: English, हिंदी (Hindi), मराठी (Marathi). "Continue". |
| `mobile/otp` | Progress 2 of 4. Code entry with SMS auto-read where available, resend countdown, safety note, "Verify". (A phone-number screen precedes it with the same style as web step 1.) |
| `mobile/link-accounts` | Progress 3 of 4. "Link your accounts safely", three reassurances, "Link accounts" (opens the Account Aggregator flow), "Skip for now". |
| `mobile/all-set` | Progress 4 of 4. Green check, "You're all set, Rahul", first readiness score card, prompt to turn on fingerprint lock, "Go to home". |

Money SOS must be usable even if the user skips linking accounts.

---

## 9. Signed-in app shell

### Web (`/app`)
- **Sidebar (248px, night):** logo · **Money SOS** button (raised night button with the red mic chip; always one click away) · primary: Home, Ask Saathi, Alerts (quiet count), Cases, Family · collapsible sections with small uppercase labels: **Money** (Insights, Transactions, Subscriptions, Statements; open by default), **Planning** (Goals, Budget, What if, Money profile, Monthly review), **Borrow & recover** (Compare loans, Money back). Open/closed state is remembered (`saathi.nav.sections`) and the section holding the current page opens itself, so the default view fits a 768px-tall window. Rows are 36px, 14px medium labels, 18px icons; the active row has a soft cyan tint, a cyan icon and a 3px cyan accent. The list scrolls with a thin scrollbar that only shows on hover and a soft bottom fade. · user card at the bottom (name + city) opens the account menu: Settings, Data and consents, Language, Help and support, Log out.
- **Top bar (68px, surface, bottom hairline):** breadcrumb · search "Search or jump to…" with a `Ctrl K` / `⌘K` hint (opens a command palette: pages, cases, actions like "Start Money SOS") · **Acting for** switcher (You / family members; changes whose data the app shows and is reflected in a night pill on case pages) · language · notifications bell with unread dot (opens a right-side drawer of alerts) · avatar (opens the profile menu).
- **Profile menu:** name and masked phone, Settings, Data and consents, Language, Help and support, Log out (red, separated).
- **First-run home:** "Welcome to Saathi, Rahul", setup checklist panel with progress (verify number ✓, link accounts, add family), readiness empty state ("Link accounts to see your score"), and a night banner "Money SOS works right away".
- **Returning home:** the v1 dashboard (`web/dashboard`).
- **Session:** idle timeout after 15 minutes shows "You've been signed out to keep your account safe" with a "Log in again" button.
- **≤1200px:** sidebar collapses to icons (72px): every page as an icon with a floating tooltip, sections separated by hairlines, the user card's menu opening to the right. **≤768px:** sidebar becomes a bottom tab bar (Home, Alerts, Family, More) with SOS as a floating red button; More opens a sheet with the remaining pages grouped like the sidebar (including Money back and the account pages).

### Mobile app
Tab bar as v1 (Home, Alerts, Family, Money back). Profile, settings, consents and help open from the avatar on Home. The acting-for switcher appears on SOS and case screens.

---

## 10. Components

All v1 components remain (SosControl, ListeningOrb, ActingForSwitch, Ledger, SourceNote, OptionCard, AlertRow, ReadinessRing, TimelineStep, ConsentRow, FamilyMemberCard, MoneyBackItem, Buttons, StatusPill, TabBar, Sidebar, Panel, ClauseExcerpt, ChatMessage). New in v2:

| Component | Specs | Props |
|---|---|---|
| **SiteHeader** | Fixed, transparent-over-hero then solid on scroll; desktop links; menu button ≤900px. | `links`, `onLogin`, `ctaHref` |
| **MobileMenu** | Full-screen night sheet, large links, two buttons at the bottom, focus trap, Esc to close, scroll lock. | `open`, `onClose`, `links` |
| **HeroDemoPhone** | Plays the loop in §7; shows the final plan when reduced motion is on; `aria-live` on the transcript. | `script`, `loop` |
| **TrustStrip** | 4 items, icon + one sentence, responsive 4 → 2 → 1. | `items` |
| **ChapterCard** | Number + title + paragraph + FactCard (big number, label, source). | `index`, `title`, `body`, `fact` |
| **ScrollStory** | Steps list + sticky phone with N screens; IntersectionObserver with a middle-band root margin; inline screens on small widths. | `steps[{title, body, bullets, screen}]` |
| **ProofLedger** | Large ledger with focusable markers linked to SourceCards by id; shared highlight state. | `lines`, `sources` |
| **FAQ** | Native disclosure list, chevron rotation, first item open. | `items` |
| **LanguageToggle** | Pill group with `aria-pressed`, native-script labels with `lang` attributes. | `value`, `onChange` |
| **PhoneField** | Fixed `+91` prefix, numeric keypad, formats as `98220 41763`. | `value`, `onChange`, `error` |
| **OtpInput** | 6 boxes, auto-advance, backspace, paste-to-fill, error state, SMS auto-fill on mobile. | `length`, `onComplete`, `error` |
| **TopBar** | Breadcrumb, CommandSearch trigger, ActingFor switcher, language, NotificationBell, Avatar menu. | `crumbs`, `actingFor`, `unread` |
| **CommandPalette** | Modal search with keyboard navigation; groups: Pages, Cases, Actions. | `open`, `onClose` |
| **ProfileMenu** | Floating menu, radius 16, shadow, separated destructive item. | `user`, `onLogout` |
| **SetupChecklist** | Progress bar + tasks with status beads and inline buttons (buttons never wrap). | `tasks` |
| **ProgressDashes** | 4 dashes for onboarding steps; ink on day, cyan on night. | `total`, `current` |

---

## 11. Quality bar

- **Performance (website):** Largest Contentful Paint under 2.5s on a mid-range Android over 4G; hero headline is real text (not an image); fonts preloaded with `font-display: swap`; total JavaScript for the landing page under ~60 KB gzipped (excluding the framework).
- **SEO:** unique `<title>` and meta description per page, Open Graph image (night hero with headline), semantic headings (one `h1` per page), `lang` attribute, sitemap and robots file.
- **Accessibility:** WCAG 2.1 AA contrast; visible focus ring (3px cyan); all interactive elements reachable by keyboard; menu and command palette trap focus; the hero demo is decorative but its transcript is announced politely; layouts survive 200% browser zoom (web) and 130% text size (app).
- **Languages:** English, Hindi, Marathi; test the longest strings on 360px-wide screens.
- **Privacy:** no third-party trackers on the landing page without a cookie/consent notice.

---

## 12. Cursor prompts (run in order)

**Prompt 1 — tokens and components check**
> Read `docs/design/SAATHI_DESIGN_SYSTEM.md` (v2). Confirm the v1 tokens and components exist in `apps/web` and `apps/mobile`; add anything missing from §2–§4 and the new components in §10. Don't change screens yet. List what you added.

**Prompt 2 — landing page**
> Build the public website in `apps/web` from `docs/design/saathi-landing.html`: route `/` with `SiteHeader`, `MobileMenu`, the 11 sections in §6, `HeroDemoPhone`, `ScrollStory`, `ProofLedger`, `FAQ` and footer. Match copy, layout and the motion specs in §7, including reduced-motion behaviour and the ≤1080 / ≤900 / ≤560 breakpoints. Add page metadata and an Open Graph image. Keep the landing page's JavaScript light.

**Prompt 3 — log in**
> Build `/login` from `web/login` and `web/otp` in `docs/design/saathi-auth-and-onboarding.html` with `PhoneField` and `OtpInput`, wired to the existing OTP auth API. Include the error, lockout and redirect rules in §8 and the mobile layout under 900px.

**Prompt 4 — signed-in shell**
> Rebuild the web app shell from `web/shell-first-run` and §9: sidebar with Money SOS, top bar with breadcrumb, command palette (Ctrl/⌘ K), acting-for switcher, language, notifications drawer and profile menu; first-run home with `SetupChecklist`; returning users see the v1 dashboard. Add idle sign-out and the collapsed (≤1200px) and bottom-tab (≤768px) layouts.

**Prompt 5 — mobile onboarding**
> In `apps/mobile`, build the five onboarding screens in §8 (`mobile/welcome`, `mobile/language`, phone number, `mobile/otp`, `mobile/link-accounts`, `mobile/all-set`) with `ProgressDashes`, SMS code auto-fill where supported, and the Account Aggregator flow from "Link accounts". Money SOS must work if the user skips linking.

**Prompt 6 — polish and QA**
> Compare every page and screen side by side with the HTML references and fix differences. Run Lighthouse on `/` and `/login` (target: performance ≥ 90 on mobile, accessibility ≥ 95) and fix issues. Test keyboard navigation, reduced motion, 200% zoom, dark mode on the website, and Marathi strings at 360px. List anything you couldn't fix.

---

## 13. Do and don't

**Do:** keep red for SOS and fraud · show a source for every statistic and every amount · keep one primary action per view · use night only for emergencies (app) and the hero, final CTA and menu (website) · write in plain sentence case.

**Don't:** add parallax, particle effects or scroll-jacking · animate every section on scroll · use stock photos of smiling families · show partner logos without agreements · put the Paytm logo on a standalone product without permission · use all-caps labels or decorative gradients on cards.

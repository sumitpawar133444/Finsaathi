# Deploy FinSaathi 2.0: API on Render, website on Vercel

This is the **demo deployment** of FinSaathi 2.0:

- **API:** the FastAPI service in `services/saathi_api`, run as a Docker web service on Render, with a free Render
  PostgreSQL database.
- **Website:** `apps/website`, served by Vercel. It calls the API on its own origin under `/api` (a Vercel rewrite to
  Render), so the HttpOnly refresh cookie stays first-party and no CORS is needed. The live case timeline is a
  WebSocket, which Vercel rewrites can't carry, so the website connects straight to Render for it.

## Current deployment

| Part | URL | Notes |
| --- | --- | --- |
| API (Render) | `https://finsaathi-9sh6.onrender.com` | Health: `/health`. API docs: `/docs`. |
| Website (Vercel) | `https://finsaathi-eight.vercel.app` | Calls the API through `/api`. |

These settings must match it:

- **Render (finsaathi-api > Environment):** `SAATHI_API_PUBLIC_URL=https://finsaathi-9sh6.onrender.com` and
  `SAATHI_WEB_ORIGINS=https://finsaathi-eight.vercel.app`.
- **Vercel (Settings > Environment Variables):** `VITE_SAATHI_API_ORIGIN=https://finsaathi-9sh6.onrender.com`,
  `VITE_SITE_URL=https://finsaathi-eight.vercel.app` and `VITE_SAATHI_DEMO_TOOLS=true`. Redeploy after changing them.
- **`apps/website/vercel.json`:** the `/api` rewrite and the CSP `connect-src` point at
  `https://finsaathi-9sh6.onrender.com` and `wss://finsaathi-9sh6.onrender.com`.

The rest of this guide explains how to set up a deployment like this one from scratch.

The root `Dockerfile` and the root `vercel.json` belong to the v1 app (see "Deploy to Vercel (v1)" in the README). Don't
use them for 2.0.

The API runs with `SAATHI_ENV=dev`. Production mode can't send sign-in codes by SMS yet, and it refuses the mock
Account Aggregator, bureau and speech providers. See [Limitations](#limitations) before putting real people on it.

## 1. API on Render

### Option A: Blueprint (`render.yaml`)

1. Push the branch. In Render, choose **New > Blueprint**, connect the repository and pick branch
   `feature/finsaathi-coach`. Render reads `render.yaml` from the repo root.
2. Render creates the `finsaathi-db` PostgreSQL database and the `finsaathi-api` web service, both on the free plan in
   Singapore. `SAATHI_JWT_SECRET` and `MOCK_AA_WEBHOOK_SECRET` are generated for you.
3. Render then asks for each `sync: false` variable. Fill them in from the [table below](#environment-variables).
   Render asks only once, when the Blueprint is first created. Change them later under **finsaathi-api > Environment**.
4. After the first deploy, open the service and copy its URL (Render adds a random suffix; the current one is
   `https://finsaathi-9sh6.onrender.com`). Set `SAATHI_API_PUBLIC_URL` to it and update the website (step 2 below).

### Option B: by hand

1. **New > PostgreSQL**: name `finsaathi-db`, region **Singapore**, plan **Free**. After it is created, copy its
   **Internal Database URL**.
2. **New > Web Service**: connect the repository and fill in:

   | Field | Value |
   | --- | --- |
   | Name | `finsaathi-api` |
   | Branch | `feature/finsaathi-coach` |
   | Region | Singapore (same region as the database) |
   | Language / Runtime | Docker |
   | Root Directory | *(empty: the repo root)* |
   | Dockerfile Path | `services/saathi_api/Dockerfile` |
   | Docker Build Context Directory | `.` |
   | Docker Command | *(empty: the image entrypoint)* |
   | Health Check Path | `/health` |
   | Instance Type | Free |
   | Auto-Deploy | On Commit |

3. Under **Environment**, add every variable in the table below. Set `DATABASE_URL` to the Internal Database URL.
4. Create the service. The first build takes a few minutes. With `MIGRATE_ON_START=true`, the entrypoint
   (`infra/docker/saathi-api-entrypoint.sh`) runs `alembic upgrade head` before it starts uvicorn on Render's `PORT`.

### Environment variables

| Variable | Value | Notes |
| --- | --- | --- |
| `SAATHI_ENV` | `dev` | Demo mode (see Limitations). |
| `DATABASE_URL` | Render's internal Postgres URL | Blueprint: wired from `finsaathi-db`. Both `postgresql://` and `postgres://` work. No quotes. |
| `MIGRATE_ON_START` | `true` | Safe with one instance. |
| `WEB_CONCURRENCY` | `1` | One process: the mock AA keeps consents in memory. |
| `FORWARDED_ALLOW_IPS` | `*` | Trust Render's proxy, so rate limits see real clients. |
| `AA_PROVIDER` | `mock` | |
| `SIGNALS_SCHEDULER_ENABLED` | `true` | |
| `LOG_LEVEL` | `INFO` | |
| `SAATHI_JWT_SECRET` | long random string | Blueprint generates it. |
| `MOCK_AA_WEBHOOK_SECRET` | long random string | Blueprint generates it. |
| `SPEECH_PROVIDER` | `sarvam` | Needs `SARVAM_API_KEY`, or the API refuses to start. Use `mock` for a demo without voice. |
| `SARVAM_API_KEY` | your Sarvam AI key | Required while `SPEECH_PROVIDER=sarvam`. |
| `SAATHI_API_PUBLIC_URL` | `https://finsaathi-9sh6.onrender.com` | The Render URL. The mock AA builds consent-screen links and its webhook target from it. |
| `SAATHI_WEB_ORIGINS` | `https://finsaathi-eight.vercel.app` | Website origins, comma separated, no trailing slash. The AA may only send the browser back to these. |
| `SAATHI_ENCRYPTION_KEYS` | `k1:<base64 key>` | Recommended. Empty uses the public dev key (synthetic data only). |
| `SAATHI_ENCRYPTION_ACTIVE_KEY` | `k1` | The key ID that encrypts. |
| `SAATHI_BLIND_INDEX_KEY` | `<base64 key>` | Recommended. Don't change it once data exists: phone lookups break. |
| `SAATHI_HELPLINE` | e.g. `1800-000-0000` | Optional. The number Saathi gives in chat when someone asks for a person. |
| `SAATHI_OPENAI_API_KEY` | OpenAI-compatible key | Optional. Empty uses the offline deterministic mock. |

Optional variables can be left empty. Generate each base64 key (32 random bytes) with:

```bash
python -c "import base64,os; print(base64.b64encode(os.urandom(32)).decode())"
```

Run it twice: once for the `k1:` encryption key, once for the blind-index key. Keys go only into the Render
dashboard, never into the repo.

If `DATABASE_URL` is unset or blank, the image falls back to a SQLite file in `/data/db`
(`SAATHI_DEFAULT_DATABASE_URL`). On Render, always use Postgres: the container disk is wiped on every deploy and
restart.

### Troubleshooting

**`sqlalchemy.exc.ArgumentError: Could not parse SQLAlchemy URL from given URL string`** (older builds), or
**`DATABASE_URL is not a valid database URL (scheme "...")`**, when `alembic upgrade head` runs at container start.
`DATABASE_URL` is set on the service but isn't a usable URL. Usually it's empty, wrapped in quotes, or has the variable
name pasted into the value. Current builds ignore surrounding spaces and quotes and treat a blank value as unset. Fix it
under **finsaathi-api > Environment**, then redeploy:

- **Set it** to the **Internal Database URL** from the `finsaathi-db` page (**Connections**), with no quotes, e.g.
  `postgresql://saathi:<password>@dpg-xxxxxxxx-a/saathi`. Paste only the URL, not `DATABASE_URL=...`.
- **Blueprint:** make sure `render.yaml` still links it with `fromDatabase` (`name: finsaathi-db`,
  `property: connectionString`), and that the database exists in the same region. Then sync the Blueprint.
- **Or remove the `DATABASE_URL` key** (don't leave it empty) to start on the SQLite fallback. On the free plan that file
  is ephemeral: every deploy, restart and spin-down wipes it, so all accounts and cases disappear. Use it only to check
  that the service boots.

The error message shows the scheme and host but never the password.

## 2. Website on Vercel

1. In `apps/website/vercel.json`, replace `finsaathi-9sh6.onrender.com` with your Render host if it differs. It
   appears three times: in the `/api` rewrite and twice in the CSP `connect-src`. Vercel rewrites can't read
   environment variables, so the origin is written in the file. Commit and push.
2. In Vercel, choose **Add New > Project** and import the repository. Then set:
   - **Root Directory:** `apps/website`.
   - **Include files outside the root directory in the Build Step:** on. This is the default; the build reads
     `apps/mobile/lib/l10n` and `data/samples`, and installs from the root `package-lock.json`.
   - **Framework, install, build and output:** leave them alone. `apps/website/vercel.json` sets Vite, installs with
     `npm ci --workspace apps/website` from the repo root, runs `npm run build` and serves `dist`.
   - **Production branch:** `feature/finsaathi-coach`, or deploy it as a preview.
3. **Settings > Environment Variables** (read at build time, so redeploy after changing them):

   | Variable | Value |
   | --- | --- |
   | `VITE_SAATHI_DEMO_TOOLS` | `true`: the seed and time-travel buttons the demo needs |
   | `VITE_SITE_URL` | `https://finsaathi-eight.vercel.app`: absolute Open Graph and canonical URLs, and the sitemap |
   | `VITE_SAATHI_API_ORIGIN` | `https://finsaathi-9sh6.onrender.com`: the live case timeline connects here directly (`wss://`) |
   | `VITE_SAATHI_HELPLINE` | Optional: shows the call button |

4. Deploy. Then add the Vercel URL to `SAATHI_WEB_ORIGINS` on Render if it isn't there yet.

With `VITE_SAATHI_API_ORIGIN` empty, the website opens the WebSocket on its own origin under `/api`, as it does behind
nginx (`apps/website/Dockerfile`). On Vercel that fails, and the case page stays usable without live updates.

## 3. Check the deployment

1. `https://<render-url>/health` returns 200. The first request after a quiet spell can take about a minute while the
   free instance wakes up.
2. `https://<render-url>/docs` shows the API docs (dev mode only).
3. Open the Vercel URL and go to **Log in**. Use the demo buttons there to load the Rahul scenario or Priya's coach
   data (they need `VITE_SAATHI_DEMO_TOOLS=true`). Or call the seed route directly:
   `curl -X POST "https://<render-url>/dev/seed/priya?stage=mid_month"`.
4. Sign in as **Priya**, `+91 00000 00301` (`+910000000301`), with code `123456`. Rahul (`+91 00000 00101`) and
   Baba (`+91 00000 00102`) use the same code after loading the Rahul scenario.
5. Open a case and check that the timeline shows **Live**. If it shows "Reconnecting", check `VITE_SAATHI_API_ORIGIN` and
   the CSP `connect-src` in `apps/website/vercel.json`.

## Limitations

- **Dev mode is open.** `/dev/*` (seed, time travel, run signals), `/docs` and the mock AA's consent screens need no
  sign-in, and the sign-in code is always `123456`. Use synthetic data only. Anyone with the URL can reset the demo.
- **Ephemeral files on the free plan.** Uploaded photos and documents go to `/data/objects` on the container disk,
  which is wiped on every deploy, restart and spin-down. Database rows survive in Postgres, but their attached files
  don't. Render's free PostgreSQL also expires after a fixed period; check Render's current free-tier terms.
- **Cold starts.** Free instances sleep when idle, which also pauses the signals job.
- **Real production** needs `SAATHI_ENV=production` plus an SMS provider for sign-in codes, a licensed Account
  Aggregator (`AA_PROVIDER=setu` and the `SETU_*` values), a real bureau, `SARVAM_API_KEY`, real encryption and
  blind-index keys, persistent object storage, and a paid instance in an Indian region (spec §11 data residency).
  Render's regions don't include India.
- **Mobile certificate pinning.** Release builds should pin the API's certificate (`SAATHI_CERT_PINS`). Render rotates
  its managed certificates, so pin a key you control (a custom domain with your own certificate) or plan an app
  update before each rotation.

## Mobile app against Render

From `apps/mobile`:

```bash
flutter build apk --release --dart-define=SAATHI_API_URL=https://finsaathi-9sh6.onrender.com --dart-define=SAATHI_DEMO_TOOLS=true
```

Add `--dart-define=SAATHI_CERT_PINS=<base64 sha256>` for a pinned build, or `--dart-define=SAATHI_HELPLINE=...`. The app
talks to the API directly, including the `wss://` case timeline, so it needs no Vercel settings.

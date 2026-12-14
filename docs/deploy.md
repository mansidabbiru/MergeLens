# Deploying MergeLens

MergeLens runs on three free services:

| Part | Where | What it does |
|---|---|---|
| Database | **Neon** (Postgres 17) | Stores users, repositories, analyses |
| API (FastAPI + Semgrep) | **Render**, Docker, free plan | Runs `backend/Dockerfile.prod` |
| Website (React) | **Vercel** | Serves `frontend/` and forwards `/api/*` to Render |

```
Browser ──> https://mergelens.vercel.app ──(/api/*)──> https://mergelens-api.onrender.com ──> Neon
```

Because the browser only ever talks to the Vercel address, the login cookie is
first-party and no tokens or keys ever reach the frontend.

## The files that make this work

| File | Purpose |
|---|---|
| `backend/Dockerfile.prod` | Production image: runtime dependencies only, non-root user, runs `alembic upgrade head` then uvicorn on `$PORT` |
| `render.yaml` | Render Blueprint: Docker web service, free plan, health check `/api/health`, auto-deploy **off** |
| `frontend/vercel.json` | Vite build, `/api/*` rewrite to Render, SPA fallback, no CDN caching of API answers |
| `deploy/render.env.example` | Every environment variable Render needs, and where each value comes from |

The API refuses to start in production if a required setting is missing or unsafe
(for example `COOKIE_SECURE` not `true`), and the error names the setting.

## Memory check (Render free plan: 0.1 CPU, 512 MB RAM)

Measured with the production settings:

| | Peak memory |
|---|---|
| API idle (uvicorn, after migrations) | ~125 MB |
| Semgrep scanning all of mergelens-demo (18 Python files, `--jobs=1`) | ~115 MB |
| Total while an analysis runs | ~250 MB, about half of the 512 MB |

Analyses run one at a time, and Semgrep uses a single worker.

## Free-plan limits

- **Render** puts the API to sleep after 15 minutes without traffic. The next visit
  takes about a minute while it wakes up. If the first page shows an error, wait and
  refresh.
- **Neon** suspends the database when idle and wakes it on the next query. The API
  checks each connection before using it, so this is invisible.
- **Render** restarts free services from time to time. A restart during an analysis
  marks it failed ("interrupted"); click Analyze again.

---

## Step by step

Steps 1 to 4 prepare accounts and values and deploy nothing. Steps 5 to 8 deploy.

### 1. Create the Neon database (needs your Neon login)

1. Go to <https://neon.tech> and sign up (signing in with GitHub is fine).
2. **Create project**: name `mergelens`, Postgres version **17**, region
   **AWS Asia Pacific (Singapore)** (region ID `aws-ap-southeast-1`). That matches
   `region: singapore` in `render.yaml`. Both services must be in the same region, so
   every database query stays inside Singapore.
3. On the project dashboard click **Connect**. Turn **Connection pooling off**, then
   copy the connection string. It looks like
   `postgresql://neondb_owner:...@ep-....ap-southeast-1.aws.neon.tech/neondb?sslmode=require`.
   Check that it contains `ap-southeast-1`: that confirms the Singapore region.
4. Keep it somewhere private, such as a password manager. **It contains the database
   password: never paste it into chat, an issue or a file in git.**

You don't need to create tables. The API creates them on its first start (`alembic upgrade head`).

### 2. Make a production encryption key (on your computer)

In a terminal, inside `backend` with your virtual environment active:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep the output private, like the database URL. Use a new key, not the one in your local
`.env`.

### 3. Get the GitHub App values (needs your GitHub login)

GitHub > your profile picture > **Settings** > **Developer settings** > **GitHub Apps** >
your MergeLens app > **General**:

- **Client ID**: copy it.
- **Client secrets** > **Generate a new client secret**: copy it right away, because
  GitHub shows it only once. Your local one keeps working.
- **App slug**: the last part of the app's public page URL, `github.com/apps/<slug>`.

Don't change any URLs yet. That's step 7.

### 4. (Optional) Gemini key

Use the key from your local `.env`, or create one at <https://aistudio.google.com/apikey>.
Without one, reports load without the AI review.

### 5. Deploy the API on Render (needs your Render login and approval)

1. Go to <https://render.com> and sign up with GitHub.
2. **New** > **Blueprint**. Connect your GitHub account if asked, and give Render
   access to the **MergeLens** repository only.
3. Pick the repository and the **main** branch. Render finds `render.yaml` and shows
   one service, `mergelens-api`.
4. Fill in the values it asks for:

   | Key | Value |
   |---|---|
   | `FRONTEND_URL` | `https://mergelens.vercel.app` (the Vercel name you will pick in step 6) |
   | `DATABASE_URL` | Neon connection string from step 1 |
   | `TOKEN_ENCRYPTION_KEY` | Key from step 2 |
   | `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_APP_SLUG` | From step 3 |
   | `GEMINI_API_KEY` | From step 4, or leave empty |

5. Click **Apply**. The first build takes a few minutes. The log should end with
   `Running upgrade ...` lines from Alembic and then `Uvicorn running on http://0.0.0.0:10000`.
6. Open `https://mergelens-api.onrender.com/api/health/db`. It should say
   `{"database":"ok"}`.
   - If Render gave the service a different address, tell me the address. I'll
     update `frontend/vercel.json` to match.

### 6. Deploy the website on Vercel (needs your Vercel login and approval)

1. Go to <https://vercel.com> and sign up with GitHub.
2. **Add New** > **Project** > import **MergeLens**.
3. **Project Name**: `mergelens`. **Root Directory**: click Edit and choose `frontend`.
   Vercel detects Vite. Leave the build settings as they are. No environment variables
   are needed.
4. Click **Deploy**. When it finishes, note the address, such as `https://mergelens.vercel.app`.
   - If the address isn't `https://mergelens.vercel.app`, open Render > mergelens-api
     > **Environment**, change `FRONTEND_URL` to the real address, and save.
     Render restarts the API.

### 7. Point the GitHub App at production (needs your GitHub login)

On the GitHub App's **General** page:

- **Homepage URL**: your Vercel address.
- **Callback URL**: click **Add Callback URL** and add
  `https://<your Vercel address>/api/auth/github/callback`. Keep the localhost one, so
  local development still works.
- Click **Save changes**.

### 8. Try it

1. Open your Vercel address in a private window and click **Sign in with GitHub**.
2. **Repositories** > **Refresh from GitHub**. You should see mergelens-demo.
3. Open a scenario pull request and click **Analyze**. Wait for the score.
4. **Overview** should now show it.

If something fails, Render > mergelens-api > **Logs** shows the API's error. Every
error message names what went wrong, never a secret.

## Later deploys

`autoDeployTrigger` is `off`, so pushing to main does **not** deploy the API. To deploy,
open Render > mergelens-api > **Manual Deploy** > **Deploy latest commit**. Vercel
deploys the website automatically on every push to main. Pull requests get preview
addresses, which can't sign in because GitHub only knows the production callback URL.

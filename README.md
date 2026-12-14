# MergeLens

> Know the impact before you merge.

[![CI](https://github.com/mansidabbiru/MergeLens/actions/workflows/ci.yml/badge.svg)](https://github.com/mansidabbiru/MergeLens/actions/workflows/ci.yml)

MergeLens analyzes a GitHub pull request before you merge it. It downloads the PR's code,
finds every file that depends on what changed, measures the complexity of the changed
functions, runs security rules on the changed lines, checks whether tests changed too, and
turns all of that into a **0–100 risk score you can trace back to evidence**. Google's
Gemini API then writes a plain-language review, and it may cite only findings the engine
actually produced.

**Live demo:** https://merge-lens-nine.vercel.app (sign in with GitHub; the free server
takes about a minute to wake up)

![Overview dashboard](docs/screenshots/overview.png)

![Pull requests with their risk scores](docs/screenshots/pull-requests.png)

## What it does

- **Sign in with GitHub** through a GitHub App. MergeLens can only read the repositories
  you install it on, and never writes to them.
- **Dependency impact:** parses Python with tree-sitter and builds an import graph with
  networkx. It shows which files import the changed code, directly or two hops away, with
  the `file:line` of each import as evidence. The report draws this as an interactive
  graph (React Flow): click a file to see why it's affected.
- **Complexity:** cyclomatic complexity of the functions the diff actually touches.
- **Security:** 13 custom Semgrep rules (SQL built from strings, `shell=True`, `eval`,
  unsafe `pickle`/`yaml`, TLS verification off, hard-coded secrets, weak hashes and more).
  Only findings on changed lines count. Each finding has a fingerprint that survives
  moved lines.
- **Tests:** for each changed file, did its test change, does one exist, or is there none?
- **Risk score v1.0.0:** five weighted factors. Missing data is never treated as safe, and
  every point is explained in the report.
- **AI review (Gemini, optional):** a summary, risk explanation, affected modules,
  suggested tests and review actions. Claims that cite evidence the engine didn't produce
  are downgraded to "suggestion". If Gemini is unavailable, the report still loads.
- **Dashboard and history:** counts, average score, risk distribution, most affected files,
  and every past analysis with filters.

## The demo scenarios

[mergelens-demo](https://github.com/mansidabbiru/mergelens-demo) is a small shop app with
three pull requests that show the range:

| PR | Change | Score |
|---|---|---|
| #1 | Trim dashes in `slugify`, with a test change | **7 · low** |
| #2 | Change rounding in `shop/payment.py`, which 8 modules depend on | **33 · medium** |
| #3 | New order export with SQL built from a string, `eval`, `shell=True` and a hard-coded token | **41 · medium** (4 findings) |

`backend/tests/test_demo_scenarios.py` runs the real pipeline, including Semgrep, on a copy
of that repository and fails if any of these numbers change.

## How it works

```mermaid
flowchart LR
    browser([Browser]) --> vercel[React app on Vercel]
    vercel -- "/api/* rewrite" --> api[FastAPI on Render]
    api --> neon[(Neon Postgres)]
    api -- OAuth, REST, tarball --> github[GitHub]
    api --> semgrep[[Semgrep]]
    api -- evidence only --> gemini[Gemini]
```

Analyses run in the background. The page polls every 2 seconds and shows each stage
(listing files, downloading, analyzing, saving, AI review). See
**[docs/architecture.md](docs/architecture.md)** for the full sequence diagram, the
scoring formula and the database schema.

### Risk score

| Factor | Weight |
|---|---|
| Changed files (count and lines) | 15% |
| Dependencies (direct and two-hop importers) | 25% |
| Complexity of changed functions | 20% |
| Static analysis findings on changed lines | 25% |
| Tests for the changed files | 15% |

0–30 low · 31–60 medium · 61–80 high · 81–100 critical. Every constant lives in
[`backend/app/scoring/config.py`](backend/app/scoring/config.py).

## Security choices

- GitHub tokens are encrypted with Fernet and never sent to the browser. The session cookie
  is `HttpOnly`, `Secure` and `SameSite=Lax`, and the database stores only its SHA-256 hash.
- Sign-in uses OAuth with PKCE and a state check.
- Every route checks repository access first. Someone else's private repository gets the
  same 404 as one that doesn't exist.
- Downloaded code is unpacked with limits on size and file count, and with no links and
  no `../` paths. It is never executed or imported.
- Gemini receives a compact evidence bundle (paths, findings, edges, scores), not the
  repository.
- In production, the API refuses to start if a required setting is missing or unsafe.

## Tech stack

| | |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL 17 |
| Analysis | tree-sitter, networkx, Semgrep, Google Gemini (`google-genai`) |
| Frontend | React 19, TypeScript, Vite, TanStack Query, Tailwind CSS, Recharts, React Flow |
| Quality | pytest, ruff, mypy (strict), Vitest, Testing Library, oxlint, GitHub Actions |
| Hosting | Render (Docker), Neon, Vercel |

## Run it locally

Requirements: Docker Desktop and Git. To run without Docker, you need Python 3.11+ and
Node 22+.

```bash
cp .env.example .env      # then fill in the GitHub App and encryption key values
docker compose up --build
```

- Frontend: http://localhost:5173
- API health: http://localhost:8000/api/health
- API docs: http://localhost:8000/api/docs

## Tests

```bash
# Backend (needs Postgres: docker compose up -d db)
cd backend
pytest              # API, analysis, scoring, AI, dashboard, demo scenarios
ruff check . && ruff format --check . && mypy app tests

# Frontend
cd frontend
npm test && npm run lint && npm run typecheck && npm run build
```

CI runs all of this on every pull request. It also builds the production Docker image and
checks that Alembic migrations match the models.

## Repository layout

```
backend/    FastAPI API and the analysis engine (Python)
frontend/   React + TypeScript + Vite dashboard
docs/       Architecture, deployment guide, demo script, screenshots
deploy/     Production environment variable checklist
```

## Deployment

Neon (database), Render (API, Docker) and Vercel (website), all in Singapore. Step-by-step
guide: [docs/deploy.md](docs/deploy.md).

## Limitations

- Deep analysis is for Python. Other files are listed and counted, but not parsed.
- Dependency detection follows imports up to two hops. Dynamic imports and reflection are
  not seen.
- On the free plan the API sleeps after 15 minutes idle, and one analysis runs at a time.

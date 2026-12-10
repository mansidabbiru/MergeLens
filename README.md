# MergeLens

> Know the impact before you merge.

MergeLens analyzes a GitHub pull request before you merge it: which files
changed, which other files depend on them, what static analysis finds, and
how risky the change is overall, with a plain-language explanation generated
by Google's Gemini API.

**Status:** Day 1 of 14. Project skeleton only.

## Run it locally

Requirements: Docker Desktop and Git. To run without Docker: Python 3.11+ and
Node 22+.

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: http://localhost:5173
- API health: http://localhost:8000/api/health
- API docs: http://localhost:8000/api/docs

## Repository layout

```
backend/   FastAPI API and the analysis engine (Python)
frontend/  React + TypeScript + Vite dashboard
docs/      Architecture notes and diagrams
```

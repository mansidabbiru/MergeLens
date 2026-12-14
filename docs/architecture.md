# Architecture

## System

```mermaid
flowchart LR
    user([Reviewer's browser])
    subgraph Vercel
        spa[React app<br/>Vite, TanStack Query]
    end
    subgraph Render["Render (Docker, Singapore)"]
        api[FastAPI API]
        job[Background analysis job<br/>one at a time]
        semgrep[[Semgrep<br/>13 custom rules]]
    end
    db[(Neon Postgres 17<br/>Singapore)]
    gh[GitHub<br/>OAuth + REST API]
    gemini[Google Gemini API]

    user -- "pages" --> spa
    user -- "/api/* (same origin)" --> spa
    spa -- "rewrite /api/*" --> api
    api --> db
    api -- "sign-in, repos, PRs" --> gh
    api --> job
    job -- "tarball of the PR's head commit" --> gh
    job --> semgrep
    job --> db
    job -- "evidence bundle only" --> gemini
```

- The browser only talks to the Vercel address. `/api/*` is forwarded to Render, so the
  session cookie is first-party (`HttpOnly`, `Secure`, `SameSite=Lax`) and no token ever
  reaches JavaScript.
- GitHub tokens are encrypted (Fernet) before they're stored. Sessions store only a hash of
  the cookie value.
- Every repository, PR and analysis route checks `user_repositories` first. Another
  user's private repository gets the same 404 as one that doesn't exist.

## One analysis

```mermaid
sequenceDiagram
    autonumber
    participant UI as React app
    participant API as FastAPI
    participant Job as Background job
    participant GH as GitHub
    participant AI as Gemini

    UI->>API: POST /api/pull-requests/{id}/analyses
    API->>GH: refresh PR (newest head commit)
    API-->>UI: 202 queued (+ Location)
    loop every 2 s while queued or running
        UI->>API: GET /api/analyses/{id}
        API-->>UI: status + stage
    end
    API->>Job: run in background
    Job->>GH: list PR files (with patches)
    Job->>GH: download tarball of head commit
    Note over Job: unpack safely (size, file count,<br/>no links, no path escapes)
    Note over Job: parse Python (tree-sitter)<br/>import graph (networkx), depth 2<br/>complexity of changed functions<br/>match tests to changed files
    Job->>Job: Semgrep on changed .py files, keep findings on changed lines
    Job->>Job: risk score v1.0.0 (5 weighted factors)
    Job->>Job: save files, edges, findings, score
    Job->>AI: evidence bundle (ids F1, E1, C1, S1)
    AI-->>Job: structured JSON review
    Note over Job: drop citations to ids that don't exist,<br/>uncited claims become "suggestion"
    Job->>Job: save recommendations
    UI->>API: GET /api/analyses/{id}
    API-->>UI: full report
```

The score is saved before the AI step. If Gemini is unavailable, rate-limited or slow, the
report still loads, and the report says why there is no AI review.

## Risk score (v1.0.0)

| Factor | Weight | How the 0–100 factor score is computed |
|---|---|---|
| Changed files | 15% | Average of files × 8 and lines ÷ 10, each capped at 100 |
| Dependencies | 25% | Files that import the change: direct count 1, two hops 0.5; × 12, capped at 100 |
| Complexity | 20% | Highest cyclomatic complexity of a changed function: 0 at ≤ 5, 100 at ≥ 20, linear between |
| Static analysis | 25% | Semgrep findings on changed lines: error 40, warning 15, info 5; at most 2 per rule; capped at 100 |
| Tests | 15% | Per changed source file: its test changed 0, a test exists 50, no test 100; averaged |

A factor with no data scores 50 and the report shows "Partial data": unknown code is never
called safe. Total = Σ weight × factor, rounded half-up. Categories: 0–30 low, 31–60 medium,
61–80 high, 81–100 critical. Every constant is in `backend/app/scoring/config.py`.

## Database

```mermaid
erDiagram
    users ||--o{ sessions : "signs in"
    users ||--o| github_tokens : "has (encrypted)"
    users ||--o{ user_repositories : "may see"
    repositories ||--o{ user_repositories : ""
    repositories ||--o{ pull_requests : ""
    pull_requests ||--o{ analyses : "score history"
    users ||--o{ analyses : "requested"
    analyses ||--o{ changed_files : ""
    analyses ||--o{ dependency_edges : ""
    analyses ||--o{ findings : ""
    analyses ||--o{ recommendations : ""

    users {
        bigint id PK
        bigint github_id UK
        string login
        string name
        string avatar_url
    }
    sessions {
        bigint id PK
        bigint user_id FK
        string token_hash "SHA-256 of the cookie"
        timestamptz expires_at
        timestamptz last_seen_at
    }
    github_tokens {
        bigint id PK
        bigint user_id FK
        text access_token_encrypted
        text refresh_token_encrypted
        timestamptz access_token_expires_at
    }
    repositories {
        bigint id PK
        bigint github_id UK
        string full_name
        bool private
        string default_branch
        timestamptz synced_at
    }
    user_repositories {
        bigint user_id PK, FK
        bigint repository_id PK, FK
    }
    pull_requests {
        bigint id PK
        bigint repository_id FK
        int number "unique per repo"
        string title
        string state
        string head_sha
        int additions
        int deletions
    }
    analyses {
        bigint id PK
        bigint pull_request_id FK
        bigint requested_by_id FK
        string head_sha
        enum status "queued running succeeded failed"
        string stage
        int risk_score
        enum risk_category
        jsonb factor_scores
        string scoring_version
        text summary "AI"
        string ai_status
        text error_message
    }
    changed_files {
        bigint id PK
        bigint analysis_id FK
        string path
        enum change_type
        enum parse_status
        int max_complexity
        enum test_match
    }
    dependency_edges {
        bigint id PK
        bigint analysis_id FK
        string changed_path
        string dependent_path
        enum relation "direct indirect"
        int depth
        string evidence "file:line chain"
    }
    findings {
        bigint id PK
        bigint analysis_id FK
        string rule_id
        enum severity
        string path
        int start_line
        string fingerprint "stable across moved lines"
    }
    recommendations {
        bigint id PK
        bigint analysis_id FK
        enum kind
        string title
        text body
        enum basis "evidence or suggestion"
        jsonb evidence_refs
        int position
    }
```

Re-analyzing a PR adds a new `analyses` row, so a PR's score history is kept. The dashboard
counts each PR's newest successful analysis.

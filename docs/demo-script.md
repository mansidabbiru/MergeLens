# Demo video script (about 3 minutes)

**Before recording**
- Open https://merge-lens-nine.vercel.app a few minutes early, so the free server is awake.
- Sign in, and analyze all three demo PRs once, so the dashboard has data. Then click
  **Analyze again** on PR #2 during the recording, so viewers see it run live.
- Browser at 100% zoom, a 1280–1440 px wide window, notifications off.
- Tools: OBS Studio (free), or Windows' built-in **Win + Alt + R** (Xbox Game Bar).

| # | Time | On screen | What to say |
|---|---|---|---|
| 1 | 0:00–0:15 | Overview page | "Code review often misses what a change *affects*: the files that import it, the risky lines, the missing tests. MergeLens works that out before you merge." |
| 2 | 0:15–0:30 | Repositories, then mergelens-demo | "It's a GitHub App. I sign in with GitHub, pick a repository, and see its open pull requests." |
| 3 | 0:30–0:55 | Open PR #2 "Apply discounts after tax", click **Analyze again** and let the stages tick by | "Clicking Analyze downloads the PR's exact commit, parses the Python, builds an import graph, runs Semgrep and scores it. It runs in the background, and the page polls for progress." |
| 4 | 0:55–1:25 | Score card (33 · medium), then the factor breakdown | "The score is 33 out of 100, and every point is explained. The change itself is small, but eight other files import this one, so dependencies carry most of the score." |
| 5 | 1:25–1:50 | Dependency graph: click `shop/refunds.py`, then an indirect file | "Red is what changed, orange imports it directly, yellow two hops away. Click any file and it shows the exact import line that connects it." |
| 6 | 1:50–2:15 | Open PR #3, the findings list | "This PR adds an order export. Semgrep finds four problems on the changed lines: SQL built from a string, eval, shell=True, and a hard-coded token. Each has the rule, the line and the code." |
| 7 | 2:15–2:35 | AI review section, pointing at an "evidence" badge and a "suggestion" badge | "Gemini writes the review from an evidence bundle. It can only cite findings the engine produced. Anything it can't back up is labelled a suggestion." |
| 8 | 2:35–2:50 | History, then Overview | "Every run is kept, so you can see how a PR's risk changed. The overview sums it up across repositories." |
| 9 | 2:50–3:00 | README on GitHub, showing the architecture diagram | "FastAPI, Postgres, React, Semgrep and Gemini, with about 190 tests in CI, deployed on Render, Neon and Vercel. Links are in the description." |

**After recording**
- Trim the start and end. Add captions if you can (YouTube can generate them).
- Upload to YouTube as **Unlisted**, and add the link to the top of the README and your
  résumé.
- Never show the Render **Environment** tab, your `.env` file or the GitHub App's
  secrets page on screen.

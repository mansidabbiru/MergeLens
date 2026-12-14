"""Day 12: the Overview dashboard's numbers and the History list.

The analyses are written straight to the database, so each expected number can be worked
out by hand, and then checked again with a plain SQL query.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import Analysis, ChangedFile, PullRequest, Repository
from app.models.enums import AnalysisStatus, ChangeType, ParseStatus, RiskCategory, TestMatch
from tests.fake_github import FakeGitHub
from tests.helpers import sign_in

SUCCEEDED = AnalysisStatus.SUCCEEDED


@pytest.fixture
def signed_in(auth_client: TestClient, github: FakeGitHub) -> Iterator[TestClient]:
    sign_in(auth_client, github)
    yield auth_client


def demo_prs(client: TestClient) -> dict[int, int]:
    """PR number -> id for mergelens-demo (listing them syncs them from the fake GitHub)."""
    repos = client.get("/api/repositories").json()["items"]
    repo_id = next(r["id"] for r in repos if r["name"] == "mergelens-demo")
    prs = client.get(f"/api/repositories/{repo_id}/pull-requests?state=all").json()["items"]
    return {p["number"]: p["id"] for p in prs}


def add_analysis(
    db: Session,
    pr: int,
    status: AnalysisStatus = SUCCEEDED,
    score: int | None = None,
    category: RiskCategory | None = None,
    files: tuple[str, ...] = (),
) -> Analysis:
    analysis = Analysis(
        pull_request_id=pr,
        head_sha="a" * 40,
        status=status,
        risk_score=score,
        risk_category=category,
    )
    db.add(analysis)
    db.flush()
    db.add_all(
        ChangedFile(
            analysis_id=analysis.id,
            path=path,
            change_type=ChangeType.MODIFIED,
            parse_status=ParseStatus.PARSED,
            test_match=TestMatch.NO_TEST_FOUND,
        )
        for path in files
    )
    db.flush()
    return analysis


def test_a_new_user_gets_an_empty_overview(signed_in: TestClient) -> None:
    body = signed_in.get("/api/overview").json()
    assert body == {
        "pull_requests_analyzed": 0,
        "analyses_run": 0,
        "average_score": None,
        "high_or_critical": 0,
        "distribution": [
            {"category": c, "count": 0} for c in ["low", "medium", "high", "critical"]
        ],
        "recent": [],
        "top_files": [],
    }
    assert signed_in.get("/api/analyses").json()["items"] == []


@pytest.fixture
def seeded(signed_in: TestClient, db: Session) -> dict[int, int]:
    prs = demo_prs(signed_in)
    # PR 1 was analyzed twice: only the newer score (41) counts.
    add_analysis(db, prs[1], score=90, category=RiskCategory.CRITICAL, files=("shop/old.py",))
    add_analysis(
        db, prs[1], score=41, category=RiskCategory.MEDIUM, files=("shop/payment.py", "README.md")
    )
    add_analysis(db, prs[2], score=7, category=RiskCategory.LOW, files=("shop/payment.py",))
    add_analysis(
        db, prs[3], score=72, category=RiskCategory.HIGH, files=("shop/payment.py", "shop/cart.py")
    )
    # A failed run after a success keeps the success; one with no success is not counted.
    add_analysis(db, prs[3], status=AnalysisStatus.FAILED)
    add_analysis(db, prs[4], status=AnalysisStatus.RUNNING)
    return prs


def test_overview_counts_each_prs_newest_successful_analysis(
    signed_in: TestClient, seeded: dict[int, int]
) -> None:
    body = signed_in.get("/api/overview").json()

    assert body["pull_requests_analyzed"] == 3
    assert body["analyses_run"] == 6
    assert body["average_score"] == 40.0  # (41 + 7 + 72) / 3
    assert body["high_or_critical"] == 1  # the 90 was replaced by 41
    assert {d["category"]: d["count"] for d in body["distribution"]} == {
        "low": 1,
        "medium": 1,
        "high": 1,
        "critical": 0,
    }
    assert [(r["pr_number"], r["status"]) for r in body["recent"]] == [
        (4, "running"),
        (3, "failed"),
        (3, "succeeded"),
        (2, "succeeded"),
        (1, "succeeded"),
    ]
    assert body["recent"][0]["repository_full_name"] == "octo-mansi/mergelens-demo"
    assert [(f["path"], f["pull_requests"], f["highest_score"]) for f in body["top_files"]] == [
        ("shop/payment.py", 3, 72),
        ("shop/cart.py", 1, 72),
        ("README.md", 1, 41),
    ]


def test_overview_matches_a_plain_sql_check(
    signed_in: TestClient, seeded: dict[int, int], db: Session
) -> None:
    """The same numbers from hand-written SQL, as you would check them in psql."""
    body = signed_in.get("/api/overview").json()
    row = db.execute(
        text(
            """
            WITH latest AS (
              SELECT DISTINCT ON (a.pull_request_id) a.risk_score, a.risk_category
              FROM analyses a
              JOIN pull_requests p ON p.id = a.pull_request_id
              JOIN user_repositories ur ON ur.repository_id = p.repository_id
              JOIN users u ON u.id = ur.user_id
              WHERE a.status = 'succeeded' AND u.login = 'octo-mansi'
              ORDER BY a.pull_request_id, a.id DESC
            )
            SELECT count(*), round(avg(risk_score), 1),
                   count(*) FILTER (WHERE risk_category IN ('high', 'critical'))
            FROM latest
            """
        )
    ).one()
    assert (body["pull_requests_analyzed"], body["average_score"], body["high_or_critical"]) == (
        row[0],
        float(row[1]),
        row[2],
    )


def test_history_lists_every_analysis_with_filters(
    signed_in: TestClient, seeded: dict[int, int]
) -> None:
    page = signed_in.get("/api/analyses?per_page=2").json()
    assert page["total"] == 6
    assert [i["pr_number"] for i in page["items"]] == [4, 3]
    assert page["items"][0]["pr_title"]

    failed = signed_in.get("/api/analyses?status=failed").json()
    assert [i["pr_number"] for i in failed["items"]] == [3]

    medium = signed_in.get("/api/analyses?risk=medium").json()
    assert [(i["pr_number"], i["risk_score"]) for i in medium["items"]] == [(1, 41)]

    assert signed_in.get("/api/analyses?risk=extreme").status_code == 422


def test_other_peoples_analyses_never_show(
    signed_in: TestClient, seeded: dict[int, int], db: Session
) -> None:
    repo = Repository(
        github_id=999,
        owner="stranger",
        name="secret",
        full_name="stranger/secret",
        private=True,
        html_url="https://github.com/stranger/secret",
    )
    db.add(repo)
    db.flush()
    pr = PullRequest(
        repository_id=repo.id,
        github_id=99901,
        number=1,
        title="secret",
        author_login="stranger",
        state="open",
        head_sha="c" * 40,
        head_branch="x",
        base_branch="main",
        html_url="https://github.com/stranger/secret/pull/1",
        github_created_at="2026-12-01T00:00:00Z",
        github_updated_at="2026-12-01T00:00:00Z",
    )
    db.add(pr)
    db.flush()
    add_analysis(db, pr.id, score=99, category=RiskCategory.CRITICAL, files=("secret.py",))

    body = signed_in.get("/api/overview").json()
    assert body["pull_requests_analyzed"] == 3
    assert body["high_or_critical"] == 1
    assert all(f["path"] != "secret.py" for f in body["top_files"])
    assert signed_in.get("/api/analyses").json()["total"] == 6

    signed_in.cookies.clear()
    assert signed_in.get("/api/overview").status_code == 401
    assert signed_in.get("/api/analyses").status_code == 401

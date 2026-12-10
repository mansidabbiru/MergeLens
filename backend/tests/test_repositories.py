"""Repositories and pull requests: sync from the fake GitHub, access rules, GitHub failures."""

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Analysis, GithubToken, PullRequest, Repository, User
from app.models.enums import AnalysisStatus, RiskCategory
from tests.fake_github import FakeGitHub
from tests.helpers import sign_in


@pytest.fixture
def signed_in(auth_client: TestClient, github: FakeGitHub) -> TestClient:
    sign_in(auth_client, github)
    return auth_client


def demo_repo_id(client: TestClient) -> int:
    repos = client.get("/api/repositories").json()["items"]
    return int(next(r["id"] for r in repos if r["name"] == "mergelens-demo"))


def test_repositories_require_sign_in(auth_client: TestClient) -> None:
    assert auth_client.get("/api/repositories").status_code == 401


def test_first_visit_syncs_repositories_from_github(
    signed_in: TestClient, github: FakeGitHub
) -> None:
    response = signed_in.get("/api/repositories")

    assert response.status_code == 200
    body = response.json()
    assert [r["full_name"] for r in body["items"]] == [
        "octo-mansi/MergeLens",  # sorted ignoring case
        "octo-mansi/mergelens-demo",
        "octo-mansi/private-notes",
    ]
    assert body["total"] == 3
    assert body["install_url"] == "https://github.com/apps/mergelens-test/installations/new"
    # 3 repos at 2 per page: the client followed the Link header to page 2.
    assert github.api_paths().count("/user/installations/111/repositories") == 2


def test_second_visit_reads_the_database_only(signed_in: TestClient, github: FakeGitHub) -> None:
    signed_in.get("/api/repositories")
    calls = len(github.api_paths())

    assert signed_in.get("/api/repositories").json()["total"] == 3
    assert len(github.api_paths()) == calls


def test_refresh_removes_repos_no_longer_installed(
    signed_in: TestClient, github: FakeGitHub
) -> None:
    gone_id = signed_in.get("/api/repositories").json()["items"][2]["id"]
    github.repos.pop()  # the user removed private-notes from the installation

    body = signed_in.get("/api/repositories?refresh=true").json()

    assert body["total"] == 2
    assert signed_in.get(f"/api/repositories/{gone_id}").status_code == 404


def test_repositories_are_paginated(signed_in: TestClient) -> None:
    body = signed_in.get("/api/repositories?page=2&per_page=2").json()

    assert [r["name"] for r in body["items"]] == ["private-notes"]
    assert (body["page"], body["per_page"], body["total"]) == (2, 2, 3)


def test_per_page_is_capped(signed_in: TestClient) -> None:
    response = signed_in.get("/api/repositories?per_page=500")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_someone_elses_repository_is_not_found(signed_in: TestClient, db: Session) -> None:
    other = Repository(
        github_id=999,
        owner="stranger",
        name="secret",
        full_name="stranger/secret",
        private=True,
        html_url="https://github.com/stranger/secret",
    )
    db.add(other)
    db.flush()

    # Same answer as a repo that does not exist: we never confirm it is there.
    assert signed_in.get(f"/api/repositories/{other.id}").status_code == 404
    assert signed_in.get(f"/api/repositories/{other.id}/pull-requests").status_code == 404
    assert signed_in.get("/api/repositories/123456").status_code == 404


def test_pull_requests_sync_and_filter_by_state(signed_in: TestClient) -> None:
    repo_id = demo_repo_id(signed_in)

    open_prs = signed_in.get(f"/api/repositories/{repo_id}/pull-requests").json()
    assert [p["number"] for p in open_prs["items"]] == [3, 2, 1]  # newest update first
    assert open_prs["items"][0]["head_branch"] == "scenario-3"
    assert open_prs["items"][0]["latest_analysis"] is None

    merged = signed_in.get(f"/api/repositories/{repo_id}/pull-requests?state=merged").json()
    assert [p["number"] for p in merged["items"]] == [4]
    everything = signed_in.get(f"/api/repositories/{repo_id}/pull-requests?state=all").json()
    assert everything["total"] == 5

    detail = signed_in.get(f"/api/repositories/{repo_id}").json()
    assert (detail["pr_count"], detail["open_pr_count"]) == (5, 3)
    assert detail["synced_at"] is not None


def test_pull_request_list_shows_the_latest_analysis(signed_in: TestClient, db: Session) -> None:
    repo_id = demo_repo_id(signed_in)
    signed_in.get(f"/api/repositories/{repo_id}/pull-requests")
    pr = db.scalars(select(PullRequest).where(PullRequest.number == 3)).one()
    for score in (20, 64):  # two runs: only the newer one should show
        db.add(
            Analysis(
                pull_request_id=pr.id,
                head_sha=pr.head_sha,
                status=AnalysisStatus.SUCCEEDED,
                risk_score=score,
                risk_category=RiskCategory.HIGH if score > 50 else RiskCategory.LOW,
            )
        )
        db.flush()

    items = signed_in.get(f"/api/repositories/{repo_id}/pull-requests").json()["items"]

    latest = items[0]["latest_analysis"]
    assert latest["risk_score"] == 64
    assert latest["risk_category"] == "high"


def test_pull_request_detail_fetches_line_counts(signed_in: TestClient, db: Session) -> None:
    repo_id = demo_repo_id(signed_in)
    pr_id = signed_in.get(f"/api/repositories/{repo_id}/pull-requests").json()["items"][0]["id"]

    detail = signed_in.get(f"/api/pull-requests/{pr_id}").json()

    assert (detail["additions"], detail["deletions"], detail["changed_files_count"]) == (40, 3, 2)
    assert detail["repository"]["full_name"] == "octo-mansi/mergelens-demo"


def test_pull_request_detail_falls_back_to_cache_when_github_is_busy(
    signed_in: TestClient, github: FakeGitHub
) -> None:
    repo_id = demo_repo_id(signed_in)
    pr_id = signed_in.get(f"/api/repositories/{repo_id}/pull-requests").json()["items"][0]["id"]
    github.rate_limited = True

    response = signed_in.get(f"/api/pull-requests/{pr_id}")

    assert response.status_code == 200
    assert response.json()["number"] == 3


def test_rate_limit_becomes_429_with_retry_after(signed_in: TestClient, github: FakeGitHub) -> None:
    github.rate_limited = True

    response = signed_in.get("/api/repositories")

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limited"
    assert 1 <= int(response.headers["Retry-After"]) <= 120


def test_revoked_github_access_signs_the_user_out(
    signed_in: TestClient, github: FakeGitHub, db: Session
) -> None:
    github.revoked = True  # e.g. the user uninstalled the App on github.com

    assert signed_in.get("/api/repositories").status_code == 401
    assert db.scalar(select(GithubToken)) is None
    assert signed_in.get("/api/auth/me").status_code == 401  # the session is gone too
    assert db.scalar(select(User)) is not None  # the account itself stays


def test_github_timeout_becomes_502(signed_in: TestClient, github: FakeGitHub) -> None:
    def time_out(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectTimeout("timed out", request=request)

    github.handle = time_out  # type: ignore[method-assign]

    response = signed_in.get("/api/repositories")

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "upstream_unavailable"

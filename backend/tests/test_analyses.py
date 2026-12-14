"""Day 8: POST an analysis, let the background job run, poll the result."""

from collections.abc import Iterable, Iterator
from contextlib import nullcontext
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.gemini import AiUnavailable
from app.ai.prompt import EvidenceBundle
from app.ai.schemas import AiReview, ReviewItem
from app.analysis import pipeline
from app.analysis.security.semgrep_runner import ScanResult, SecurityFinding
from app.main import app
from app.models import Analysis, PullRequest, Repository, User
from app.models.enums import AnalysisStatus, Severity
from app.services.analysis_jobs import (
    INTERRUPTED,
    JobContext,
    get_job_context,
    recover_interrupted,
    run_analysis,
)
from tests.fake_github import FakeGitHub
from tests.helpers import TEST_SETTINGS, sign_in
from tests.test_snapshot import TOP, make_tarball

SAMPLE_REPO = Path(__file__).parent / "fixtures" / "sample_repo"


def sample_tarball() -> bytes:
    files = {
        f"{TOP}/{path.relative_to(SAMPLE_REPO).as_posix()}": path.read_bytes()
        for path in SAMPLE_REPO.rglob("*")
        if path.is_file()
    }
    return make_tarball(files)


def fake_scan(root: Path, paths: Iterable[str]) -> ScanResult:
    """Semgrep stand-in: one warning in payment.py, so the test needs no Semgrep install."""
    finding = SecurityFinding(
        "mergelens.weak-hash",
        Severity.WARNING,
        "MD5 is broken.",
        "app/payment.py",
        5,
        5,
        "digest = hashlib.md5(data)",
        "f" * 64,
    )
    return ScanResult(findings=[finding] if "app/payment.py" in paths else [])


@pytest.fixture
def signed_in(
    auth_client: TestClient, github: FakeGitHub, db: Session, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    """Signed in, with the background job wired to the test database and the fake GitHub.
    TestClient runs background tasks right after the response, so each POST returns only
    once the job has finished."""
    sign_in(auth_client, github)
    github.tarball = sample_tarball()
    github.pr_files[2] = [
        {"filename": "app/payment.py", "status": "modified", "additions": 3, "deletions": 1},
        {"filename": "README.md", "status": "modified", "additions": 1, "deletions": 0},
    ]
    monkeypatch.setattr(pipeline, "run_semgrep", fake_scan)
    app.dependency_overrides[get_job_context] = lambda: JobContext(
        settings=TEST_SETTINGS,
        open_session=lambda: nullcontext(db),
        open_http=lambda: nullcontext(github.client()),
    )
    yield auth_client


def pr_id(client: TestClient, number: int = 2) -> int:
    repos = client.get("/api/repositories").json()["items"]
    repo_id = next(r["id"] for r in repos if r["name"] == "mergelens-demo")
    prs = client.get(f"/api/repositories/{repo_id}/pull-requests").json()["items"]
    return int(next(p["id"] for p in prs if p["number"] == number))


def test_analysis_runs_in_the_background_and_is_saved(signed_in: TestClient) -> None:
    response = signed_in.post(f"/api/pull-requests/{pr_id(signed_in)}/analyses")

    assert response.status_code == 202
    started = response.json()
    assert started["status"] == "queued"  # the answer was sent before the job ran
    assert response.headers["location"] == f"/api/analyses/{started['id']}"

    report = signed_in.get(f"/api/analyses/{started['id']}").json()
    assert report["status"] == "succeeded", report["error_message"]
    assert report["stage"] is None
    assert report["head_sha"] == f"{2:040d}"
    assert 0 <= report["risk_score"] <= 100
    assert report["risk_category"] in {"low", "medium", "high", "critical"}
    assert report["scoring_version"] == "1.0.0"
    assert [f["key"] for f in report["factors"]] == [
        "changed_files",
        "dependencies",
        "complexity",
        "static_analysis",
        "tests",
    ]
    assert round(sum(f["points"] for f in report["factors"])) == report["risk_score"]

    files = {f["path"]: f for f in report["changed_files"]}
    assert files["app/payment.py"]["parse_status"] == "parsed"
    assert files["app/payment.py"]["test_match"] == "test_exists"
    assert files["app/payment.py"]["matched_test_path"] == "tests/test_payment.py"
    assert files["README.md"]["language"] is None

    edges = [
        (e["dependent_path"], e["relation"], e["evidence"]) for e in report["dependency_edges"]
    ]
    assert edges == [
        ("app/orders.py", "direct", "app/orders.py:3"),
        ("app/checkout.py", "indirect", "app/checkout.py:1 -> app/orders.py:3"),
    ]
    assert [(f["rule_id"], f["start_line"]) for f in report["findings"]] == [
        ("mergelens.weak-hash", 5)
    ]
    # No Gemini key in the test settings: the report loads anyway, without the AI part.
    assert report["ai_status"] == "unavailable"
    assert report["ai_message"].startswith("AI review is off")
    assert report["summary"] is None
    assert report["recommendations"] == []


class FakeReviewer:
    def __init__(self, result: AiReview | Exception) -> None:
        self.result = result
        self.bundles: list[EvidenceBundle] = []

    def review(self, bundle: EvidenceBundle) -> AiReview:
        self.bundles.append(bundle)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def use_reviewer(db: Session, github: FakeGitHub, reviewer: FakeReviewer) -> None:
    app.dependency_overrides[get_job_context] = lambda: JobContext(
        settings=TEST_SETTINGS,
        open_session=lambda: nullcontext(db),
        open_http=lambda: nullcontext(github.client()),
        reviewer=reviewer,
    )


def test_the_ai_review_is_saved_with_checked_citations(
    signed_in: TestClient, github: FakeGitHub, db: Session
) -> None:
    review = AiReview(
        summary="Changes payment rounding; two files import it.",
        risk_explanation=[
            ReviewItem(
                title="Weak hash", body="MD5 may be used.", basis="evidence", evidence_ids=["F1"]
            ),
            ReviewItem(
                title="Invented", body="A bug in line 999.", basis="evidence", evidence_ids=["F42"]
            ),
        ],
        affected_modules=[
            ReviewItem(
                title="Check orders",
                body="It imports payment.",
                basis="evidence",
                evidence_ids=["E1"],
            ),
        ],
        suggested_tests=[ReviewItem(title="Test rounding", body="Add cases.", basis="suggestion")],
        review_actions=[],
    )
    reviewer = FakeReviewer(review)
    use_reviewer(db, github, reviewer)
    analysis_id = signed_in.post(f"/api/pull-requests/{pr_id(signed_in)}/analyses").json()["id"]

    report = signed_in.get(f"/api/analyses/{analysis_id}").json()
    assert report["status"] == "succeeded"
    assert report["ai_status"] == "ok"
    assert report["ai_message"] is None
    assert report["summary"] == "Changes payment rounding; two files import it."
    items = [
        (r["kind"], r["title"], r["basis"], r["evidence_refs"]) for r in report["recommendations"]
    ]
    assert items == [
        (
            "risk_explanation",
            "Weak hash",
            "evidence",
            [{"id": "F1", "label": "weak-hash at app/payment.py:5"}],
        ),
        # It cited a finding that does not exist: shown as the AI's suggestion, not evidence.
        ("risk_explanation", "Invented", "suggestion", []),
        (
            "affected_module",
            "Check orders",
            "evidence",
            [{"id": "E1", "label": "app/orders.py depends on app/payment.py"}],
        ),
        ("suggested_test", "Test rounding", "suggestion", []),
    ]
    # Gemini got our measurements, not the repository.
    [bundle] = reviewer.bundles
    assert bundle.data["risk"]["score_0_to_100"] == report["risk_score"]


def test_an_ai_failure_never_fails_the_analysis(
    signed_in: TestClient, github: FakeGitHub, db: Session
) -> None:
    use_reviewer(db, github, FakeReviewer(AiUnavailable("rate_limited", "quota")))
    analysis_id = signed_in.post(f"/api/pull-requests/{pr_id(signed_in)}/analyses").json()["id"]

    report = signed_in.get(f"/api/analyses/{analysis_id}").json()
    assert report["status"] == "succeeded"
    assert report["risk_score"] is not None
    assert report["ai_status"] == "rate_limited"
    assert "free-tier limit" in report["ai_message"]

    use_reviewer(db, github, FakeReviewer(RuntimeError("boom")))
    analysis_id = signed_in.post(f"/api/pull-requests/{pr_id(signed_in)}/analyses").json()["id"]
    report = signed_in.get(f"/api/analyses/{analysis_id}").json()
    assert (report["status"], report["ai_status"]) == ("succeeded", "failed")


def test_a_running_analysis_is_returned_instead_of_starting_another(
    signed_in: TestClient, db: Session
) -> None:
    pr = pr_id(signed_in)
    running = Analysis(pull_request_id=pr, head_sha="a" * 40, status=AnalysisStatus.RUNNING)
    db.add(running)
    db.flush()

    response = signed_in.post(f"/api/pull-requests/{pr}/analyses")
    assert response.status_code == 202
    assert response.json()["id"] == running.id
    assert db.scalar(select(Analysis).where(Analysis.id != running.id)) is None


def test_history_lists_analyses_newest_first(signed_in: TestClient) -> None:
    pr = pr_id(signed_in)
    first = signed_in.post(f"/api/pull-requests/{pr}/analyses").json()["id"]
    second = signed_in.post(f"/api/pull-requests/{pr}/analyses").json()["id"]

    history = signed_in.get(f"/api/pull-requests/{pr}/analyses").json()
    assert [a["id"] for a in history["items"]] == [second, first]
    assert history["total"] == 2


def test_a_damaged_download_fails_with_a_reason(signed_in: TestClient, github: FakeGitHub) -> None:
    github.tarball = b"not a tarball"
    analysis_id = signed_in.post(f"/api/pull-requests/{pr_id(signed_in)}/analyses").json()["id"]

    report = signed_in.get(f"/api/analyses/{analysis_id}").json()
    assert report["status"] == "failed"
    assert report["error_message"] == "The repository archive is damaged"
    assert report["finished_at"] is not None
    assert report["changed_files"] == []


def test_github_failing_during_the_job_fails_the_analysis(
    signed_in: TestClient, github: FakeGitHub, db: Session
) -> None:
    pr = pr_id(signed_in)
    user_id = db.scalar(select(User.id))
    analysis = Analysis(
        pull_request_id=pr, requested_by_id=user_id, head_sha="b" * 40, status=AnalysisStatus.QUEUED
    )
    db.add(analysis)
    db.flush()
    github.rate_limited = True

    run_analysis(analysis.id, get_overridden_context())
    db.refresh(analysis)
    assert analysis.status == AnalysisStatus.FAILED
    assert analysis.error_message is not None
    assert "rate limit" in analysis.error_message


def get_overridden_context() -> JobContext:
    context = app.dependency_overrides[get_job_context]()
    assert isinstance(context, JobContext)
    return context


def test_analyses_need_sign_in_and_access(signed_in: TestClient, db: Session) -> None:
    stranger_repo = Repository(
        github_id=999,
        owner="stranger",
        name="secret",
        full_name="stranger/secret",
        private=True,
        html_url="https://github.com/stranger/secret",
    )
    db.add(stranger_repo)
    db.flush()
    stranger_pr = PullRequest(
        repository_id=stranger_repo.id,
        github_id=99901,
        number=1,
        title="t",
        author_login="stranger",
        state="open",
        head_sha="c" * 40,
        head_branch="x",
        base_branch="main",
        html_url="https://github.com/stranger/secret/pull/1",
        github_created_at="2026-12-01T00:00:00Z",
        github_updated_at="2026-12-01T00:00:00Z",
    )
    db.add(stranger_pr)
    db.flush()
    hidden = Analysis(pull_request_id=stranger_pr.id, head_sha="c" * 40)
    db.add(hidden)
    db.flush()

    # Someone else's PR or analysis: the same 404 as one that does not exist.
    assert signed_in.post(f"/api/pull-requests/{stranger_pr.id}/analyses").status_code == 404
    assert signed_in.get(f"/api/pull-requests/{stranger_pr.id}/analyses").status_code == 404
    assert signed_in.get(f"/api/analyses/{hidden.id}").status_code == 404
    assert signed_in.get("/api/analyses/123456").status_code == 404

    signed_in.cookies.clear()
    assert signed_in.get(f"/api/analyses/{hidden.id}").status_code == 401


def test_restart_marks_interrupted_analyses_failed(signed_in: TestClient, db: Session) -> None:
    pr = pr_id(signed_in)
    cut_off = [
        Analysis(pull_request_id=pr, head_sha="d" * 40, status=AnalysisStatus.RUNNING),
        Analysis(pull_request_id=pr, head_sha="d" * 40, status=AnalysisStatus.QUEUED),
    ]
    done = Analysis(pull_request_id=pr, head_sha="d" * 40, status=AnalysisStatus.SUCCEEDED)
    db.add_all([*cut_off, done])
    db.flush()

    assert recover_interrupted(db) == 2
    for analysis in [*cut_off, done]:
        db.refresh(analysis)
    assert [a.status for a in cut_off] == [AnalysisStatus.FAILED] * 2
    assert cut_off[0].error_message == INTERRUPTED
    assert done.status == AnalysisStatus.SUCCEEDED

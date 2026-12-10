"""The schema works as designed: relationships, JSONB, CHECK constraints and cascades."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.models import Analysis, Finding, PullRequest, Repository, User
from app.models.enums import AnalysisStatus, RiskCategory, Severity
from tests.conftest import TEST_DATABASE_URL, alembic_config


def make_pull_request(db: Session) -> PullRequest:
    repo = Repository(
        github_id=1001,
        owner="mansi",
        name="mergelens-demo",
        full_name="mansi/mergelens-demo",
        html_url="https://github.com/mansi/mergelens-demo",
    )
    db.add(repo)
    db.flush()  # sends the INSERT so repo.id is filled in
    pr = PullRequest(
        repository_id=repo.id,
        github_id=2001,
        number=1,
        title="Change payment rounding",
        author_login="mansi",
        state="open",
        head_sha="a" * 40,
        head_branch="scenario-2",
        base_branch="main",
        html_url="https://github.com/mansi/mergelens-demo/pull/1",
        github_created_at=datetime.now(UTC),
        github_updated_at=datetime.now(UTC),
    )
    db.add(pr)
    db.flush()
    return pr


def test_analysis_round_trip(db: Session) -> None:
    user = User(github_id=42, login="mansi")
    db.add(user)
    pr = make_pull_request(db)
    analysis = Analysis(
        pull_request_id=pr.id,
        requested_by_id=user.id,
        head_sha=pr.head_sha,
        status=AnalysisStatus.SUCCEEDED,
        risk_score=57,
        risk_category=RiskCategory.MEDIUM,
        factor_scores={"dependency": {"score": 60, "available": True}},
        scoring_version="1.0.0",
    )
    db.add(analysis)
    db.flush()
    db.expire_all()  # forget cached objects, so the next read really comes from Postgres

    loaded = db.get(Analysis, analysis.id)
    assert loaded is not None
    assert loaded.status is AnalysisStatus.SUCCEEDED
    assert loaded.factor_scores == {"dependency": {"score": 60, "available": True}}
    assert loaded.created_at is not None


def test_check_constraint_rejects_unknown_status(db: Session) -> None:
    pr = make_pull_request(db)

    with pytest.raises(IntegrityError):
        db.execute(
            text(
                "INSERT INTO analyses (pull_request_id, head_sha, status) "
                "VALUES (:pr, :sha, 'exploded')"
            ),
            {"pr": pr.id, "sha": "b" * 40},
        )


def test_deleting_analysis_deletes_its_findings(db: Session) -> None:
    pr = make_pull_request(db)
    analysis = Analysis(pull_request_id=pr.id, head_sha=pr.head_sha)
    db.add(analysis)
    db.flush()
    db.add(
        Finding(
            analysis_id=analysis.id,
            rule_id="mergelens.python.eval-use",
            severity=Severity.ERROR,
            message="eval() runs arbitrary code",
            path="app/report.py",
            start_line=3,
            end_line=3,
            fingerprint="f" * 64,
        )
    )
    db.flush()

    db.delete(analysis)
    db.flush()

    assert db.scalar(select(func.count()).select_from(Finding)) == 0


def test_models_match_migrations(engine: Engine) -> None:
    """Fails if someone changed a model but forgot to create a migration."""
    command.check(alembic_config(TEST_DATABASE_URL))

"""Runs analyses in the background, inside the API process.

POST /analyses saves a "queued" row and answers 202 at once; FastAPI then calls run_analysis
after the response is sent. The frontend polls GET /analyses/{id} and sees the stage change:
listing files -> downloading -> analyzing -> saving -> ai review -> succeeded (or failed,
with a reason).

No Celery or Redis: a lock makes analyses run one at a time, which is plenty for a demo and
keeps memory low on a small free server. If the server restarts mid-analysis, the row would
stay "running" forever, so on startup recover_interrupted() marks such rows as failed.
"""

import logging
import threading
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx2
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.ai.gemini import GeminiReviewer, Reviewer
from app.ai.review_service import run_ai_review
from app.analysis.pipeline import PipelineResult, PrFile, run_pipeline
from app.config import Settings, get_settings
from app.db import SessionLocal
from app.errors import AppError
from app.models import (
    Analysis,
    ChangedFile,
    DependencyEdge,
    Finding,
    PullRequest,
    Repository,
    User,
)
from app.models.enums import AnalysisStatus, ChangeType, ParseStatus
from app.services.auth_service import get_access_token, sign_out_everywhere
from app.services.crypto import TokenCipher
from app.services.github_api import GitHubApi
from app.services.github_oauth import GitHubOAuthClient
from app.services.repo_snapshot import SnapshotError, repo_snapshot

logger = logging.getLogger(__name__)

ACTIVE = (AnalysisStatus.QUEUED, AnalysisStatus.RUNNING)
GITHUB_STATUS = {
    "added": ChangeType.ADDED,
    "removed": ChangeType.REMOVED,
    "renamed": ChangeType.RENAMED,
}  # "modified", "changed" and "copied" all count as modified
MAX_FILES = 300  # GitHub lists up to 3,000; past 300 the report would not be readable anyway
INTERRUPTED = "The server restarted before this analysis finished. Run it again."
UNEXPECTED = "The analysis failed unexpectedly. Try again."

_one_at_a_time = threading.Lock()


@dataclass(frozen=True)
class JobContext:
    """What a background job needs. It cannot use the request's database session or HTTP
    client: both are closed by the time the job runs. Tests swap these for fakes."""

    settings: Settings
    open_session: Callable[[], AbstractContextManager[Session]]
    open_http: Callable[[], AbstractContextManager[httpx2.Client]]
    reviewer: Reviewer | None = None  # None: Gemini, configured from settings

    def ai_reviewer(self) -> Reviewer:
        return self.reviewer or GeminiReviewer(self.settings)


def get_job_context() -> JobContext:
    """FastAPI dependency for the real thing: new sessions and clients per job."""
    return JobContext(
        settings=get_settings(),
        open_session=SessionLocal,
        open_http=lambda: httpx2.Client(timeout=httpx2.Timeout(30.0)),
    )


def queue_analysis(db: Session, pr: PullRequest, user: User) -> tuple[Analysis, bool]:
    """A new queued analysis of the PR's head commit, or the one already queued or running
    (clicking Analyze twice must not start two). The bool says whether it is new."""
    existing = db.scalar(
        select(Analysis)
        .where(Analysis.pull_request_id == pr.id, Analysis.status.in_(ACTIVE))
        .order_by(Analysis.id.desc())
        .limit(1)
    )
    if existing is not None:
        return existing, False
    analysis = Analysis(
        pull_request_id=pr.id,
        requested_by_id=user.id,
        head_sha=pr.head_sha,
        status=AnalysisStatus.QUEUED,
        stage="queued",
    )
    db.add(analysis)
    db.flush()
    return analysis, True


def run_analysis(analysis_id: int, ctx: JobContext) -> None:
    """The background task. Never raises: every failure ends up on the analysis row."""
    with _one_at_a_time, ctx.open_session() as db, ctx.open_http() as http:
        try:
            _run(db, http, ctx.settings, analysis_id, ctx.ai_reviewer())
        except Exception as exc:
            db.rollback()
            if isinstance(exc, AppError):
                message = exc.message
            elif isinstance(exc, SnapshotError):
                message = str(exc)
            else:
                logger.exception("Analysis %s failed", analysis_id)
                message = UNEXPECTED
            analysis = db.get(Analysis, analysis_id)
            if analysis is not None:
                analysis.status = AnalysisStatus.FAILED
                analysis.error_message = message
                analysis.finished_at = datetime.now(UTC)
                db.commit()


def _run(
    db: Session, http: httpx2.Client, settings: Settings, analysis_id: int, reviewer: Reviewer
) -> None:
    analysis = db.get(Analysis, analysis_id)
    if analysis is None or analysis.status != AnalysisStatus.QUEUED:
        return  # deleted, or another worker already took it
    pr = db.get_one(PullRequest, analysis.pull_request_id)
    repo = db.get_one(Repository, pr.repository_id)
    user = db.get(User, analysis.requested_by_id) if analysis.requested_by_id else None
    analysis.status = AnalysisStatus.RUNNING
    analysis.started_at = datetime.now(UTC)
    _stage(db, analysis, "listing files")
    if user is None:
        raise AppError("The account that asked for this analysis no longer exists.")

    github = _github_for(db, http, settings, user)
    pr_files = list_pr_files(github, repo.full_name, pr.number)

    _stage(db, analysis, "downloading")
    with repo_snapshot(github, repo.full_name, analysis.head_sha) as snapshot:
        _stage(db, analysis, "analyzing")
        result = run_pipeline(snapshot.root, pr_files)
    # The snapshot folder is deleted here, before we touch the database again.

    _stage(db, analysis, "saving")
    save_results(db, analysis, result)
    # The score is saved before the AI step: if Gemini fails or is slow, nothing is lost.
    _stage(db, analysis, "ai review")
    run_ai_review(db, analysis, reviewer)
    analysis.status = AnalysisStatus.SUCCEEDED
    analysis.stage = None
    analysis.finished_at = datetime.now(UTC)
    db.commit()
    logger.info("Analysis %s: score %s", analysis.id, analysis.risk_score)


def _stage(db: Session, analysis: Analysis, stage: str) -> None:
    analysis.stage = stage
    db.commit()  # committed at once, so the polling frontend sees progress


def _github_for(db: Session, http: httpx2.Client, settings: Settings, user: User) -> GitHubApi:
    oauth = GitHubOAuthClient(settings, http)
    cipher = TokenCipher(settings.token_encryption_key.get_secret_value())

    def revoked() -> None:
        sign_out_everywhere(db, user.id)
        db.commit()

    return GitHubApi(
        settings, http, lambda: get_access_token(db, user, oauth, cipher), on_unauthorized=revoked
    )


def list_pr_files(github: GitHubApi, full_name: str, number: int) -> list[PrFile]:
    files: list[PrFile] = []
    for item in github.paginate(f"/repos/{full_name}/pulls/{number}/files"):
        files.append(
            PrFile(
                path=item["filename"],
                change_type=GITHUB_STATUS.get(item["status"], ChangeType.MODIFIED),
                additions=item.get("additions", 0),
                deletions=item.get("deletions", 0),
                patch=item.get("patch"),  # missing for binary or very large diffs
                previous_path=item.get("previous_filename"),
            )
        )
        if len(files) >= MAX_FILES:
            raise AppError(
                f"This pull request changes over {MAX_FILES} files: too many to analyze."
            )
    return files


def save_results(db: Session, analysis: Analysis, result: PipelineResult) -> None:
    score = result.score
    analysis.risk_score = score.score
    analysis.risk_category = score.category
    analysis.scoring_version = score.version
    analysis.factor_scores = {
        **score.breakdown(),
        "scan_error": result.scan_error,
        "scan_warnings": result.scan_warnings,
    }
    for item in result.files:
        removed = item.pr_file.change_type == ChangeType.REMOVED
        db.add(
            ChangedFile(
                analysis_id=analysis.id,
                path=item.pr_file.path,
                change_type=item.pr_file.change_type,
                language=item.language,
                additions=item.pr_file.additions,
                deletions=item.pr_file.deletions,
                parse_status=ParseStatus.SKIPPED if removed else item.parsed.status,
                max_complexity=item.max_changed_complexity,
                functions_changed=item.functions_changed,
                test_match=item.tests.match,
                matched_test_path=item.tests.test_path,
            )
        )
    for impact in result.impacts:
        db.add(
            DependencyEdge(
                analysis_id=analysis.id,
                changed_path=impact.changed_path,
                dependent_path=impact.dependent_path,
                relation=impact.relation,
                depth=impact.depth,
                # "app/checkout.py:1 -> app/orders.py:3": each hop, toward the changed file
                evidence=" -> ".join(f"{path}:{line}" for path, line in impact.evidence),
            )
        )
    for finding in {f.fingerprint: f for f in result.findings}.values():
        db.add(
            Finding(
                analysis_id=analysis.id,
                rule_id=finding.rule_id,
                severity=finding.severity,
                message=finding.message,
                path=finding.path,
                start_line=finding.start_line,
                end_line=finding.end_line,
                evidence=finding.evidence,
                fingerprint=finding.fingerprint,
            )
        )


def recover_interrupted(db: Session) -> int:
    """Called once at startup: nothing can still be running, so any queued or running row
    was cut off by a restart. Returns how many rows were marked failed."""
    ids = db.scalars(
        update(Analysis)
        .where(Analysis.status.in_(ACTIVE))
        .values(
            status=AnalysisStatus.FAILED,
            error_message=INTERRUPTED,
            finished_at=datetime.now(UTC),
        )
        .returning(Analysis.id)
    ).all()
    db.commit()
    return len(ids)

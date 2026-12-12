"""Start an analysis, list a PR's analyses, and read one (the frontend polls this)."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Response, status
from sqlalchemy import func, select

from app.ai.review_service import AI_STATUS_MESSAGES, SECTIONS
from app.api.deps import CurrentUser, DbSession, GitHub, PageParams
from app.models import Analysis, ChangedFile, DependencyEdge, Finding, Recommendation, Repository
from app.models.enums import Severity
from app.schemas.analysis import (
    AnalysisDetail,
    AnalysisSummary,
    ChangedFileOut,
    DependencyEdgeOut,
    FactorOut,
    FindingOut,
    RecommendationOut,
)
from app.schemas.common import Page
from app.services import sync_service
from app.services.access import analysis_for_user, pull_request_for_user
from app.services.analysis_jobs import JobContext, get_job_context, queue_analysis, run_analysis

router = APIRouter(tags=["analyses"])

Jobs = Annotated[JobContext, Depends(get_job_context)]
SECTION_ORDER = {kind: i for i, (_, kind) in enumerate(SECTIONS)}
SEVERITY_ORDER = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}


@router.post(
    "/pull-requests/{pr_id}/analyses",
    response_model=AnalysisSummary,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_analysis(
    pr_id: int,
    user: CurrentUser,
    db: DbSession,
    github: GitHub,
    jobs: Jobs,
    background: BackgroundTasks,
    response: Response,
) -> AnalysisSummary:
    """Queue an analysis of the PR's newest commit and answer at once. If one is already
    queued or running, that one is returned instead of starting a second."""
    pr = pull_request_for_user(db, user, pr_id)
    repo = db.get_one(Repository, pr.repository_id)
    sync_service.refresh_pull_request(db, pr, repo, github)  # analyze the newest commit
    analysis, created = queue_analysis(db, pr, user)
    db.commit()
    if created:
        background.add_task(run_analysis, analysis.id, jobs)
    response.headers["Location"] = f"/api/analyses/{analysis.id}"
    return AnalysisSummary.model_validate(analysis)


@router.get("/pull-requests/{pr_id}/analyses", response_model=Page[AnalysisSummary])
def list_analyses(
    pr_id: int, user: CurrentUser, db: DbSession, pagination: PageParams
) -> Page[AnalysisSummary]:
    """A PR's analyses, newest first: its score history."""
    pr = pull_request_for_user(db, user, pr_id)
    where = Analysis.pull_request_id == pr.id
    total = db.scalar(select(func.count()).select_from(Analysis).where(where)) or 0
    rows = db.scalars(
        select(Analysis)
        .where(where)
        .order_by(Analysis.id.desc())
        .offset(pagination.offset)
        .limit(pagination.per_page)
    )
    return Page(
        items=[AnalysisSummary.model_validate(a) for a in rows],
        total=total,
        page=pagination.page,
        per_page=pagination.per_page,
    )


@router.get("/analyses/{analysis_id}", response_model=AnalysisDetail)
def get_analysis(analysis_id: int, user: CurrentUser, db: DbSession) -> AnalysisDetail:
    """Status while it runs; the full report once it has succeeded."""
    analysis = analysis_for_user(db, user, analysis_id)
    breakdown = analysis.factor_scores or {}
    files = db.scalars(
        select(ChangedFile).where(ChangedFile.analysis_id == analysis.id).order_by(ChangedFile.path)
    )
    edges = db.scalars(
        select(DependencyEdge)
        .where(DependencyEdge.analysis_id == analysis.id)
        .order_by(DependencyEdge.depth, DependencyEdge.dependent_path)
    )
    findings = sorted(
        db.scalars(select(Finding).where(Finding.analysis_id == analysis.id)),
        key=lambda f: (SEVERITY_ORDER[f.severity], f.path, f.start_line),
    )
    # In the report's order: why the score, what to look at, tests, then actions.
    recommendations = sorted(
        db.scalars(select(Recommendation).where(Recommendation.analysis_id == analysis.id)),
        key=lambda r: (SECTION_ORDER.get(r.kind, 99), r.position),
    )
    return AnalysisDetail(
        **AnalysisSummary.model_validate(analysis).model_dump(),
        partial=bool(breakdown.get("partial", False)),
        factors=[FactorOut(**f) for f in breakdown.get("factors", [])],
        scan_error=breakdown.get("scan_error"),
        scan_warnings=breakdown.get("scan_warnings", []),
        changed_files=[ChangedFileOut.model_validate(f) for f in files],
        dependency_edges=[DependencyEdgeOut.model_validate(e) for e in edges],
        findings=[FindingOut.model_validate(f) for f in findings],
        summary=analysis.summary,
        ai_status=analysis.ai_status,
        ai_message=AI_STATUS_MESSAGES.get(analysis.ai_status or ""),
        recommendations=[RecommendationOut.model_validate(r) for r in recommendations],
    )

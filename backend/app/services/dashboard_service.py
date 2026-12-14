"""Numbers for the Overview dashboard and rows for the History page.

Everything is limited to repositories the user can see (user_repositories), like every
other route. The dashboard reads each PR's newest *successful* analysis, so a PR that was
analyzed three times counts once, with its latest score.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import TypeVarTuple

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import Analysis, ChangedFile, PullRequest, Repository, User, UserRepository
from app.models.enums import AnalysisStatus, RiskCategory
from app.schemas.analysis import AnalysisSummary
from app.schemas.dashboard import FileCount, HistoryItem, Overview, RiskCount

Ts = TypeVarTuple("Ts")
RECENT_LIMIT = 5
TOP_FILES_LIMIT = 5


def _visible(query: Select[*Ts], user: User) -> Select[*Ts]:
    """Join an Analysis query to its PR and repository, keeping only the user's repos."""
    return (
        query.join(PullRequest, PullRequest.id == Analysis.pull_request_id)
        .join(Repository, Repository.id == PullRequest.repository_id)
        .join(UserRepository, UserRepository.repository_id == Repository.id)
        .where(UserRepository.user_id == user.id)
    )


def history_query(user: User) -> Select[Analysis, PullRequest, Repository]:
    """Analyses with their PR and repository; callers add filters, order and paging."""
    return _visible(select(Analysis, PullRequest, Repository), user)


def history_item(analysis: Analysis, pr: PullRequest, repo: Repository) -> HistoryItem:
    return HistoryItem(
        **AnalysisSummary.model_validate(analysis).model_dump(),
        repository_id=repo.id,
        repository_full_name=repo.full_name,
        pr_number=pr.number,
        pr_title=pr.title,
    )


def latest_succeeded_ids(user: User) -> Select[int]:
    """Each visible PR's newest successful analysis id (ids only grow)."""
    return _visible(
        select(func.max(Analysis.id)).where(Analysis.status == AnalysisStatus.SUCCEEDED), user
    ).group_by(Analysis.pull_request_id)


def get_overview(db: Session, user: User) -> Overview:
    latest = latest_succeeded_ids(user).scalar_subquery()
    in_latest = Analysis.id.in_(latest)

    counts = dict(
        db.execute(
            select(Analysis.risk_category, func.count())
            .where(in_latest)
            .group_by(Analysis.risk_category)
        ).all()
    )
    distribution = [RiskCount(category=c, count=counts.get(c, 0)) for c in RiskCategory]
    analyzed = sum(r.count for r in distribution)

    mean = db.scalar(select(func.avg(Analysis.risk_score)).where(in_latest))
    average = (
        float(Decimal(str(mean)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        if mean is not None
        else None
    )

    analyses_run = db.scalar(_visible(select(func.count(Analysis.id)), user)) or 0

    recent_rows = db.execute(
        history_query(user).order_by(Analysis.id.desc()).limit(RECENT_LIMIT)
    ).all()

    files = db.execute(
        select(
            Repository.full_name,
            ChangedFile.path,
            func.count(func.distinct(Analysis.pull_request_id)).label("prs"),
            func.max(Analysis.risk_score).label("highest"),
        )
        .join(Analysis, Analysis.id == ChangedFile.analysis_id)
        .join(PullRequest, PullRequest.id == Analysis.pull_request_id)
        .join(Repository, Repository.id == PullRequest.repository_id)
        .where(in_latest)
        .group_by(Repository.full_name, ChangedFile.path)
        .order_by(
            func.count(func.distinct(Analysis.pull_request_id)).desc(),
            func.max(Analysis.risk_score).desc(),
            ChangedFile.path,
        )
        .limit(TOP_FILES_LIMIT)
    ).all()

    return Overview(
        pull_requests_analyzed=analyzed,
        analyses_run=analyses_run,
        average_score=average,
        high_or_critical=counts.get(RiskCategory.HIGH, 0) + counts.get(RiskCategory.CRITICAL, 0),
        distribution=distribution,
        recent=[history_item(*row) for row in recent_rows],
        top_files=[
            FileCount(
                repository_full_name=name, path=path, pull_requests=prs, highest_score=highest
            )
            for name, path, prs, highest in files
        ],
    )

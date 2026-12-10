"""Repositories where the App is installed, and their pull requests."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import AppSettings, CurrentUser, DbSession, GitHub, PageParams
from app.models import Analysis, PullRequest, Repository, UserRepository
from app.schemas.common import Page
from app.schemas.pull_request import LatestAnalysis, PullRequestSummary
from app.schemas.repository import RepositoryDetail, RepositoryOut, RepositoryPage
from app.services import sync_service
from app.services.access import repository_for_user

router = APIRouter(prefix="/repositories", tags=["repositories"])

Refresh = Annotated[bool, Query(description="Fetch fresh data from GitHub first")]
PrState = Literal["open", "closed", "merged", "all"]


@router.get("", response_model=RepositoryPage)
def list_repositories(
    user: CurrentUser,
    db: DbSession,
    settings: AppSettings,
    github: GitHub,
    pagination: PageParams,
    refresh: Refresh = False,
) -> RepositoryPage:
    mine = select(Repository).join(
        UserRepository,
        (UserRepository.repository_id == Repository.id) & (UserRepository.user_id == user.id),
    )
    has_any = db.scalar(select(mine.exists()))
    if refresh or not has_any:  # first visit: nothing stored yet, so ask GitHub
        sync_service.sync_repositories(db, user, github)
        db.commit()

    total = db.scalar(select(func.count()).select_from(mine.subquery())) or 0
    repos = db.scalars(
        mine.order_by(func.lower(Repository.full_name))
        .offset(pagination.offset)
        .limit(pagination.per_page)
    )
    install_url = (
        f"{settings.github_web_url}/apps/{settings.github_app_slug}/installations/new"
        if settings.github_app_slug
        else None
    )
    return RepositoryPage(
        items=[RepositoryOut.model_validate(r) for r in repos],
        total=total,
        page=pagination.page,
        per_page=pagination.per_page,
        install_url=install_url,
    )


@router.get("/{repo_id}", response_model=RepositoryDetail)
def get_repository(repo_id: int, user: CurrentUser, db: DbSession) -> RepositoryDetail:
    repo = repository_for_user(db, user, repo_id)
    counts = db.execute(
        select(
            func.count(),
            func.count().filter(PullRequest.state == "open"),
        ).where(PullRequest.repository_id == repo.id)
    ).one()
    return RepositoryDetail(
        **RepositoryOut.model_validate(repo).model_dump(),
        pr_count=counts[0],
        open_pr_count=counts[1],
    )


def latest_analyses(db: Session, pr_ids: list[int]) -> dict[int, LatestAnalysis]:
    """The newest analysis of each PR, in one query (ids only grow, so max(id) is the newest)."""
    if not pr_ids:
        return {}
    newest_ids = (
        select(func.max(Analysis.id))
        .where(Analysis.pull_request_id.in_(pr_ids))
        .group_by(Analysis.pull_request_id)
    )
    rows = db.scalars(select(Analysis).where(Analysis.id.in_(newest_ids)))
    return {a.pull_request_id: LatestAnalysis.model_validate(a) for a in rows}


@router.get("/{repo_id}/pull-requests", response_model=Page[PullRequestSummary])
def list_pull_requests(
    repo_id: int,
    user: CurrentUser,
    db: DbSession,
    github: GitHub,
    pagination: PageParams,
    state: PrState = "open",
    refresh: Refresh = False,
) -> Page[PullRequestSummary]:
    repo = repository_for_user(db, user, repo_id)
    if refresh or repo.synced_at is None:
        sync_service.sync_pull_requests(db, repo, github)
        db.commit()

    query = select(PullRequest).where(PullRequest.repository_id == repo.id)
    if state != "all":
        query = query.where(PullRequest.state == state)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    prs = list(
        db.scalars(
            query.order_by(PullRequest.github_updated_at.desc(), PullRequest.number.desc())
            .offset(pagination.offset)
            .limit(pagination.per_page)
        )
    )
    latest = latest_analyses(db, [pr.id for pr in prs])
    items = [
        PullRequestSummary.model_validate(pr).model_copy(
            update={"latest_analysis": latest.get(pr.id)}
        )
        for pr in prs
    ]
    return Page(items=items, total=total, page=pagination.page, per_page=pagination.per_page)

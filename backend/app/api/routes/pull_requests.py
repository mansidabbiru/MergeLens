"""One pull request. Its analyses live in routes/analyses.py."""

import logging

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, GitHub
from app.api.routes.repositories import latest_analyses
from app.errors import NotFoundError, RateLimitedError, UpstreamError
from app.models import Repository
from app.schemas.pull_request import PullRequestDetail, PullRequestSummary
from app.schemas.repository import RepositoryOut
from app.services import sync_service
from app.services.access import pull_request_for_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pull-requests", tags=["pull requests"])


@router.get("/{pr_id}", response_model=PullRequestDetail)
def get_pull_request(
    pr_id: int, user: CurrentUser, db: DbSession, github: GitHub
) -> PullRequestDetail:
    pr = pull_request_for_user(db, user, pr_id)
    repo = db.get_one(Repository, pr.repository_id)
    try:
        sync_service.refresh_pull_request(db, pr, repo, github)
        db.commit()
    except (UpstreamError, RateLimitedError, NotFoundError) as exc:
        # GitHub is down or busy: show what we have rather than an error page.
        db.rollback()
        logger.warning("Showing cached PR %s: %s", pr.id, exc)

    summary = PullRequestSummary.model_validate(pr)
    return PullRequestDetail(
        **summary.model_dump(exclude={"latest_analysis"}),
        latest_analysis=latest_analyses(db, [pr.id]).get(pr.id),
        repository=RepositoryOut.model_validate(repo),
        head_sha=pr.head_sha,
        additions=pr.additions,
        deletions=pr.deletions,
        changed_files_count=pr.changed_files_count,
        github_created_at=pr.github_created_at,
    )

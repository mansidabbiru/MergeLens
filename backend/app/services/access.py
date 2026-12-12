"""Who may see what. Every route that takes a repo or PR id goes through these functions.

A missing row in user_repositories gives the same 404 as a repo that does not exist, so the
API never confirms that someone else's private repository exists.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.models import Analysis, PullRequest, Repository, User, UserRepository


def repository_for_user(db: Session, user: User, repository_id: int) -> Repository:
    repo = db.scalar(
        select(Repository)
        .join(UserRepository, UserRepository.repository_id == Repository.id)
        .where(Repository.id == repository_id, UserRepository.user_id == user.id)
    )
    if repo is None:
        raise NotFoundError("Repository not found")
    return repo


def pull_request_for_user(db: Session, user: User, pull_request_id: int) -> PullRequest:
    pr = db.scalar(
        select(PullRequest)
        .join(UserRepository, UserRepository.repository_id == PullRequest.repository_id)
        .where(PullRequest.id == pull_request_id, UserRepository.user_id == user.id)
    )
    if pr is None:
        raise NotFoundError("Pull request not found")
    return pr


def analysis_for_user(db: Session, user: User, analysis_id: int) -> Analysis:
    analysis = db.scalar(
        select(Analysis)
        .join(PullRequest, PullRequest.id == Analysis.pull_request_id)
        .join(UserRepository, UserRepository.repository_id == PullRequest.repository_id)
        .where(Analysis.id == analysis_id, UserRepository.user_id == user.id)
    )
    if analysis is None:
        raise NotFoundError("Analysis not found")
    return analysis

"""Copies repositories and pull requests from GitHub into our database.

The pages read from the database, so they stay fast and keep working when GitHub is slow.
A sync runs the first time a list is opened and whenever the user clicks "Refresh".
We store metadata only (names, titles, branches), never source code.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import PullRequest, Repository, User, UserRepository
from app.services.github_api import GitHubApi


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value)  # GitHub sends ISO 8601, e.g. "2026-12-10T08:12:00Z"


def upsert_repository(db: Session, data: dict[str, Any], installation_id: int) -> Repository:
    repo = db.scalar(select(Repository).where(Repository.github_id == data["id"]))
    if repo is None:
        repo = Repository(github_id=data["id"])
        db.add(repo)
    repo.installation_id = installation_id
    repo.owner = data["owner"]["login"]
    repo.name = data["name"]
    repo.full_name = data["full_name"]
    repo.private = data["private"]
    repo.default_branch = data.get("default_branch") or "main"
    repo.html_url = data["html_url"]
    db.flush()
    return repo


def sync_repositories(db: Session, user: User, github: GitHubApi) -> None:
    """Make the user's repository list match GitHub: every repo in every installation of
    the App that this user can see. Access to repos no longer there is removed."""
    seen: set[int] = set()
    for installation in github.paginate("/user/installations", items_key="installations"):
        path = f"/user/installations/{installation['id']}/repositories"
        for data in github.paginate(path, items_key="repositories"):
            seen.add(upsert_repository(db, data, installation["id"]).id)

    current = set(
        db.scalars(select(UserRepository.repository_id).where(UserRepository.user_id == user.id))
    )
    for repository_id in seen - current:
        db.add(UserRepository(user_id=user.id, repository_id=repository_id))
    if current - seen:
        db.execute(
            delete(UserRepository).where(
                UserRepository.user_id == user.id,
                UserRepository.repository_id.in_(current - seen),
            )
        )
    db.flush()


def upsert_pull_request(db: Session, repo: Repository, data: dict[str, Any]) -> PullRequest:
    """Works with both the list payload and the single-PR payload. Only the single-PR payload
    has additions, deletions and changed_files, so those are updated only when present."""
    pr = db.scalar(select(PullRequest).where(PullRequest.github_id == data["id"]))
    if pr is None:
        pr = PullRequest(github_id=data["id"], repository_id=repo.id)
        db.add(pr)
    pr.number = data["number"]
    pr.title = data["title"][:500]
    pr.author_login = (data.get("user") or {}).get("login", "ghost")  # deleted accounts
    # GitHub says "closed" for merged PRs too; merged_at tells them apart.
    pr.state = "merged" if data.get("merged_at") else data["state"]
    pr.head_sha = data["head"]["sha"]
    pr.head_branch = data["head"]["ref"]
    pr.base_branch = data["base"]["ref"]
    pr.html_url = data["html_url"]
    pr.github_created_at = _parse_time(data["created_at"])
    pr.github_updated_at = _parse_time(data["updated_at"])
    if "additions" in data:
        pr.additions = data["additions"]
        pr.deletions = data["deletions"]
        pr.changed_files_count = data["changed_files"]
    db.flush()
    return pr


def sync_pull_requests(db: Session, repo: Repository, github: GitHubApi) -> None:
    """Fetch the repo's pull requests, most recently updated first (open, closed and merged)."""
    params = {"state": "all", "sort": "updated", "direction": "desc"}
    for data in github.paginate(f"/repos/{repo.full_name}/pulls", params=params):
        upsert_pull_request(db, repo, data)
    repo.synced_at = datetime.now(UTC)
    db.flush()


def refresh_pull_request(db: Session, pr: PullRequest, repo: Repository, github: GitHubApi) -> None:
    """Fetch one PR again: gets the line counts and the newest head commit."""
    upsert_pull_request(db, repo, github.get(f"/repos/{repo.full_name}/pulls/{pr.number}"))

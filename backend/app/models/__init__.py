"""Import every model here, so Base.metadata knows all tables (Alembic relies on this)."""

from app.models.analysis import Analysis
from app.models.changed_file import ChangedFile
from app.models.dependency_edge import DependencyEdge
from app.models.finding import Finding
from app.models.github_token import GithubToken
from app.models.pull_request import PullRequest
from app.models.recommendation import Recommendation
from app.models.repository import Repository
from app.models.session import UserSession
from app.models.user import User
from app.models.user_repository import UserRepository

__all__ = [
    "Analysis",
    "ChangedFile",
    "DependencyEdge",
    "Finding",
    "GithubToken",
    "PullRequest",
    "Recommendation",
    "Repository",
    "User",
    "UserRepository",
    "UserSession",
]

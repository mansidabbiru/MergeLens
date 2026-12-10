from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import AnalysisStatus, RiskCategory
from app.schemas.repository import RepositoryOut


class LatestAnalysis(BaseModel):
    """Just enough of the newest analysis to show a badge in a list."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    status: AnalysisStatus
    risk_score: int | None
    risk_category: RiskCategory | None


class PullRequestSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: int
    title: str
    author_login: str
    state: str
    head_branch: str
    base_branch: str
    html_url: str
    github_updated_at: datetime
    latest_analysis: LatestAnalysis | None = None


class PullRequestDetail(PullRequestSummary):
    repository: RepositoryOut
    head_sha: str
    additions: int
    deletions: int
    changed_files_count: int
    github_created_at: datetime

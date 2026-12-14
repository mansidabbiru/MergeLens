"""What the Overview dashboard and the History page receive."""

from pydantic import BaseModel

from app.models.enums import RiskCategory
from app.schemas.analysis import AnalysisSummary


class HistoryItem(AnalysisSummary):
    """One analysis with the PR and repository it belongs to, so a list can link to it."""

    repository_id: int
    repository_full_name: str
    pr_number: int
    pr_title: str


class RiskCount(BaseModel):
    category: RiskCategory
    count: int


class FileCount(BaseModel):
    repository_full_name: str
    path: str
    pull_requests: int  # how many analyzed PRs changed this file
    highest_score: int  # the riskiest of those PRs' scores


class Overview(BaseModel):
    """Counts and scores use each PR's newest successful analysis, so re-running an
    analysis never counts a PR twice."""

    pull_requests_analyzed: int
    analyses_run: int  # every analysis, any status
    average_score: float | None  # None until something has been analyzed
    high_or_critical: int
    distribution: list[RiskCount]  # all four categories, low to critical, zeros included
    recent: list[HistoryItem]  # the newest analyses, any status
    top_files: list[FileCount]

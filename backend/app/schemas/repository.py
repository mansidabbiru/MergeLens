from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.common import Page


class RepositoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    owner: str
    name: str
    private: bool
    default_branch: str
    html_url: str
    synced_at: datetime | None  # when its pull requests were last fetched; None = never


class RepositoryDetail(RepositoryOut):
    open_pr_count: int
    pr_count: int


class RepositoryPage(Page[RepositoryOut]):
    # Where the user adds MergeLens to more repos. None until GITHUB_APP_SLUG is set.
    install_url: str | None

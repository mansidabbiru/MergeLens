"""The Overview dashboard's numbers and the History page's list of every analysis."""

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, PageParams
from app.models import Analysis, PullRequest
from app.models.enums import AnalysisStatus, RiskCategory
from app.schemas.common import Page
from app.schemas.dashboard import HistoryItem, Overview
from app.services.dashboard_service import get_overview, history_item, history_query

router = APIRouter(tags=["dashboard"])


@router.get("/overview", response_model=Overview)
def overview(user: CurrentUser, db: DbSession) -> Overview:
    return get_overview(db, user)


@router.get("/analyses", response_model=Page[HistoryItem])
def history(
    user: CurrentUser,
    db: DbSession,
    pagination: PageParams,
    status: Annotated[AnalysisStatus | None, Query()] = None,
    risk: Annotated[RiskCategory | None, Query()] = None,
    repository_id: Annotated[int | None, Query()] = None,
) -> Page[HistoryItem]:
    """Every analysis the user can see, newest first, optionally filtered."""
    query = history_query(user)
    if status is not None:
        query = query.where(Analysis.status == status)
    if risk is not None:
        query = query.where(Analysis.risk_category == risk)
    if repository_id is not None:
        query = query.where(PullRequest.repository_id == repository_id)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.execute(
        query.order_by(Analysis.id.desc()).offset(pagination.offset).limit(pagination.per_page)
    ).all()
    return Page(
        items=[history_item(*row) for row in rows],
        total=total,
        page=pagination.page,
        per_page=pagination.per_page,
    )

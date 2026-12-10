from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.enums import AnalysisStatus, RiskCategory
from app.models.mixins import IdMixin, TimestampMixin, str_enum


class Analysis(IdMixin, TimestampMixin, Base):
    """One run of the pipeline on one commit of a PR. Re-analyzing creates a new row,
    so a PR's score history is kept."""

    __tablename__ = "analyses"

    pull_request_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("pull_requests.id", ondelete="CASCADE"), index=True
    )
    requested_by_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    head_sha: Mapped[str] = mapped_column(String(40))
    status: Mapped[AnalysisStatus] = mapped_column(
        str_enum(AnalysisStatus, "analysis_status"), default=AnalysisStatus.QUEUED
    )
    stage: Mapped[str | None] = mapped_column(String(50))  # e.g. "downloading", "parsing"
    risk_score: Mapped[int | None] = mapped_column(Integer)
    risk_category: Mapped[RiskCategory | None] = mapped_column(
        str_enum(RiskCategory, "risk_category")
    )
    # JSONB: the breakdown's shape may change between scoring versions without a migration.
    factor_scores: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    scoring_version: Mapped[str | None] = mapped_column(String(20))
    summary: Mapped[str | None] = mapped_column(Text)
    ai_status: Mapped[str | None] = mapped_column(String(20))  # ok / unavailable / failed
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

from typing import Any

from sqlalchemy import BigInteger, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.enums import Basis, RecommendationKind
from app.models.mixins import IdMixin, str_enum


class Recommendation(IdMixin, Base):
    """One item of the AI review. `basis` replaces a fake "confidence" number: evidence items
    must reference our own finding or edge ids; suggestions are the model's ideas."""

    __tablename__ = "recommendations"

    analysis_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[RecommendationKind] = mapped_column(
        str_enum(RecommendationKind, "recommendation_kind")
    )
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    basis: Mapped[Basis] = mapped_column(str_enum(Basis, "basis"))
    evidence_refs: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    position: Mapped[int] = mapped_column(Integer, default=0)  # display order within a kind

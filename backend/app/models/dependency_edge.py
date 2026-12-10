from sqlalchemy import BigInteger, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.enums import EdgeRelation
from app.models.mixins import IdMixin, str_enum


class DependencyEdge(IdMixin, Base):
    """dependent_path depends on changed_path, found by static import analysis.

    A potential impact, never a confirmed one.
    """

    __tablename__ = "dependency_edges"

    analysis_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    changed_path: Mapped[str] = mapped_column(String(1000))
    dependent_path: Mapped[str] = mapped_column(String(1000))
    relation: Mapped[EdgeRelation] = mapped_column(str_enum(EdgeRelation, "edge_relation"))
    depth: Mapped[int] = mapped_column(Integer, default=1)
    evidence: Mapped[str | None] = mapped_column(Text)  # e.g. "from app.payment import pay"

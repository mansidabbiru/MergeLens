from sqlalchemy import BigInteger, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.enums import ChangeType, ParseStatus, TestMatch
from app.models.mixins import IdMixin, str_enum


class ChangedFile(IdMixin, Base):
    """Per-file results of one analysis."""

    __tablename__ = "changed_files"

    analysis_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    path: Mapped[str] = mapped_column(String(1000))
    change_type: Mapped[ChangeType] = mapped_column(str_enum(ChangeType, "change_type"))
    language: Mapped[str | None] = mapped_column(String(30))
    additions: Mapped[int] = mapped_column(Integer, default=0)
    deletions: Mapped[int] = mapped_column(Integer, default=0)
    parse_status: Mapped[ParseStatus] = mapped_column(str_enum(ParseStatus, "parse_status"))
    max_complexity: Mapped[int | None] = mapped_column(Integer)
    functions_changed: Mapped[int] = mapped_column(Integer, default=0)
    test_match: Mapped[TestMatch] = mapped_column(str_enum(TestMatch, "test_match"))
    matched_test_path: Mapped[str | None] = mapped_column(String(1000))

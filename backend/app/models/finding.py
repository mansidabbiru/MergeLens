from sqlalchemy import BigInteger, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.enums import Severity
from app.models.mixins import IdMixin, str_enum


class Finding(IdMixin, Base):
    """A Semgrep rule match: shown with its rule and evidence, never as a confirmed bug."""

    __tablename__ = "findings"
    __table_args__ = (UniqueConstraint("analysis_id", "fingerprint"),)

    analysis_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    rule_id: Mapped[str] = mapped_column(String(200))
    severity: Mapped[Severity] = mapped_column(str_enum(Severity, "severity"))
    message: Mapped[str] = mapped_column(Text)
    path: Mapped[str] = mapped_column(String(1000))
    start_line: Mapped[int] = mapped_column(Integer)
    end_line: Mapped[int] = mapped_column(Integer)
    evidence: Mapped[str | None] = mapped_column(Text)  # the few matching lines only
    fingerprint: Mapped[str] = mapped_column(String(64))  # de-duplicates repeated matches

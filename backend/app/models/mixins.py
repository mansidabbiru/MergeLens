"""Columns shared by most tables."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import BigInteger, DateTime, Enum, Identity, func
from sqlalchemy.orm import Mapped, mapped_column


class IdMixin:
    # bigint identity: Postgres generates the id; bigint never runs out the way int can.
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True, sort_order=-100)


class TimestampMixin:
    # timestamptz stores an absolute moment, so time zones never shift the value.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), sort_order=100
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), sort_order=100
    )


def str_enum(enum_cls: type[StrEnum], name: str) -> Enum:
    """Store a Python enum as VARCHAR plus a CHECK constraint (no Postgres ENUM type).

    Adding a value later is then a one-line migration instead of an ALTER TYPE.
    """
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=20,
        values_callable=lambda members: [m.value for m in members],
        validate_strings=True,
    )

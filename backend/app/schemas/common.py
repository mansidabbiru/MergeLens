"""Shapes shared by many endpoints."""

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """One page of a list. `total` lets the frontend show "Page 2 of 5"."""

    items: list[T]
    total: int
    page: int
    per_page: int

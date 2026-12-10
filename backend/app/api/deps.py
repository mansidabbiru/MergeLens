"""Shared FastAPI dependencies. More arrive on Day 3 (current_user) and Day 4 (repo access)."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db import get_db

DbSession = Annotated[Session, Depends(get_db)]

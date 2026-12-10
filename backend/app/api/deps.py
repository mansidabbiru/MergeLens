"""Shared FastAPI dependencies: the database session, settings, GitHub clients, current user
and pagination."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated

import httpx2
from fastapi import Depends, Query, Request
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.errors import UnauthorizedError
from app.models import User
from app.services.auth_service import get_access_token, sign_out_everywhere, user_for_session
from app.services.crypto import TokenCipher
from app.services.github_api import GitHubApi
from app.services.github_oauth import GitHubOAuthClient

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_http_client() -> Iterator[httpx2.Client]:
    # A timeout on every outside call: one slow GitHub response must not hang the server.
    with httpx2.Client(timeout=httpx2.Timeout(10.0)) as client:
        yield client


def get_oauth_client(
    settings: AppSettings, http: Annotated[httpx2.Client, Depends(get_http_client)]
) -> GitHubOAuthClient:
    return GitHubOAuthClient(settings, http)


def get_cipher(settings: AppSettings) -> TokenCipher:
    return TokenCipher(settings.token_encryption_key.get_secret_value())


OAuthClient = Annotated[GitHubOAuthClient, Depends(get_oauth_client)]
Cipher = Annotated[TokenCipher, Depends(get_cipher)]


def get_current_user(request: Request, db: DbSession, settings: AppSettings) -> User:
    """Any route that declares `user: CurrentUser` answers 401 unless signed in."""
    user = user_for_session(db, request.cookies.get(settings.session_cookie_name))
    if user is None:
        raise UnauthorizedError("Please sign in with GitHub.")
    db.commit()  # saves last_seen_at
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_github_api(
    user: CurrentUser,
    db: DbSession,
    settings: AppSettings,
    oauth: OAuthClient,
    cipher: Cipher,
    http: Annotated[httpx2.Client, Depends(get_http_client)],
) -> GitHubApi:
    """A GitHub client that acts as the signed-in user."""

    def token() -> str:
        return get_access_token(db, user, oauth, cipher)

    def revoked() -> None:
        db.rollback()  # drop any half-finished sync before saving the sign-out
        sign_out_everywhere(db, user.id)
        db.commit()

    return GitHubApi(settings, http, token, on_unauthorized=revoked)


GitHub = Annotated[GitHubApi, Depends(get_github_api)]


@dataclass(frozen=True)
class Pagination:
    page: int
    per_page: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.per_page


def get_pagination(
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Pagination:
    return Pagination(page, per_page)


PageParams = Annotated[Pagination, Depends(get_pagination)]

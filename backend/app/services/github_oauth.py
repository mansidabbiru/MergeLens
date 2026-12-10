"""Talks to GitHub's OAuth endpoints for a GitHub App: sign-in, token refresh, current user.

Uses the web application flow with PKCE (docs.github.com, "Generating a user access token
for a GitHub App"). User tokens expire after 8 hours; refresh tokens after 6 months.
"""

import base64
import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx2

from app.config import Settings
from app.errors import UnauthorizedError, UpstreamError


@dataclass(frozen=True)
class TokenSet:
    access_token: str
    access_token_expires_at: datetime | None
    refresh_token: str | None
    refresh_token_expires_at: datetime | None


@dataclass(frozen=True)
class GitHubUser:
    id: int
    login: str
    name: str | None
    avatar_url: str | None


class OAuthError(Exception):
    """GitHub refused a code or refresh token (expired, already used, or revoked)."""


def new_state() -> str:
    return secrets.token_urlsafe(32)


def new_pkce_pair() -> tuple[str, str]:
    """PKCE: we keep a random verifier and send GitHub only its SHA-256 hash (the challenge).
    A stolen authorization code is then useless without the verifier."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


def _expiry(seconds: Any) -> datetime | None:
    return datetime.now(UTC) + timedelta(seconds=int(seconds)) if seconds else None


class GitHubOAuthClient:
    def __init__(self, settings: Settings, http: httpx2.Client) -> None:
        self._settings = settings
        self._http = http

    def authorize_url(self, state: str, code_challenge: str) -> str:
        params = {
            "client_id": self._settings.github_client_id,
            "redirect_uri": self._settings.oauth_callback_url,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{self._settings.github_web_url}/login/oauth/authorize?{urlencode(params)}"

    def exchange_code(self, code: str, code_verifier: str) -> TokenSet:
        return self._token_request(
            {
                "code": code,
                "code_verifier": code_verifier,
                "redirect_uri": self._settings.oauth_callback_url,
            }
        )

    def refresh(self, refresh_token: str) -> TokenSet:
        return self._token_request({"grant_type": "refresh_token", "refresh_token": refresh_token})

    def get_user(self, access_token: str) -> GitHubUser:
        try:
            response = self._http.get(
                f"{self._settings.github_api_url}/user",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
            )
        except httpx2.HTTPError as exc:
            raise UpstreamError("GitHub is unreachable") from exc
        if response.status_code == 401:
            raise UnauthorizedError("GitHub access was revoked. Please sign in again.")
        if response.status_code != 200:
            raise UpstreamError(f"GitHub returned {response.status_code} for /user")
        data = response.json()
        return GitHubUser(
            id=data["id"],
            login=data["login"],
            name=data.get("name"),
            avatar_url=data.get("avatar_url"),
        )

    def _token_request(self, fields: dict[str, str]) -> TokenSet:
        body = {
            "client_id": self._settings.github_client_id,
            "client_secret": self._settings.github_client_secret.get_secret_value(),
            **fields,
        }
        try:
            response = self._http.post(
                f"{self._settings.github_web_url}/login/oauth/access_token",
                data=body,
                headers={"Accept": "application/json"},
            )
        except httpx2.HTTPError as exc:
            raise UpstreamError("GitHub is unreachable") from exc
        if response.status_code != 200:
            raise UpstreamError(f"GitHub returned {response.status_code} for the token request")
        data = response.json()
        # GitHub reports OAuth failures as HTTP 200 with an "error" field.
        if "error" in data:
            raise OAuthError(data.get("error_description") or data["error"])
        return TokenSet(
            access_token=data["access_token"],
            access_token_expires_at=_expiry(data.get("expires_in")),
            refresh_token=data.get("refresh_token"),
            refresh_token_expires_at=_expiry(data.get("refresh_token_expires_in")),
        )

"""The whole sign-in flow against a fake GitHub, plus token encryption and refresh."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_http_client
from app.config import Settings, get_settings
from app.db import get_db
from app.errors import UnauthorizedError
from app.main import app
from app.models import GithubToken, User, UserSession
from app.services import auth_service
from app.services.crypto import TokenCipher
from app.services.github_oauth import GitHubOAuthClient
from tests.fake_github import FakeGitHub

TEST_SETTINGS = Settings(
    github_client_id="Iv1.testclient",
    github_client_secret=SecretStr("test-secret"),
    token_encryption_key=SecretStr(Fernet.generate_key().decode()),
    frontend_url="http://testserver",
)


@pytest.fixture
def github() -> FakeGitHub:
    return FakeGitHub()


@pytest.fixture
def auth_client(db: Session, github: FakeGitHub) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS
    app.dependency_overrides[get_http_client] = github.client
    try:
        yield TestClient(app, follow_redirects=False)
    finally:
        app.dependency_overrides.clear()


def start_login(client: TestClient, github: FakeGitHub) -> str:
    """Run step 1 and return the state GitHub would send back."""
    response = client.get("/api/auth/github/login")
    assert response.status_code == 302
    query = parse_qs(urlparse(response.headers["location"]).query)
    github.expected_challenge = query["code_challenge"][0]
    return query["state"][0]


def sign_in(client: TestClient, github: FakeGitHub) -> None:
    state = start_login(client, github)
    response = client.get(f"/api/auth/github/callback?code=good-code&state={state}")
    assert response.status_code == 302
    assert response.headers["location"] == "http://testserver/"


def test_login_redirects_to_github_with_state_and_pkce(
    auth_client: TestClient, github: FakeGitHub
) -> None:
    response = auth_client.get("/api/auth/github/login")

    location = urlparse(response.headers["location"])
    query = parse_qs(location.query)
    assert location.netloc == "github.com"
    assert query["client_id"] == ["Iv1.testclient"]
    assert query["code_challenge_method"] == ["S256"]
    assert query["redirect_uri"] == ["http://testserver/api/auth/github/callback"]
    assert len(query["state"][0]) >= 32
    assert "mergelens_oauth" in response.cookies


def test_full_sign_in_creates_user_and_session(
    auth_client: TestClient, github: FakeGitHub, db: Session
) -> None:
    sign_in(auth_client, github)

    me = auth_client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json() == {
        "id": me.json()["id"],
        "login": "octo-mansi",
        "name": "Mansi",
        "avatar_url": "https://avatars.example/9001",
    }
    assert "ghu_" not in me.text  # the token never reaches the browser

    stored = db.scalar(select(GithubToken))
    assert stored is not None
    assert "ghu_" not in stored.access_token_encrypted  # encrypted at rest
    session = db.scalar(select(UserSession))
    assert session is not None
    assert session.token_hash != auth_client.cookies["mergelens_session"]  # only the hash


def test_signing_in_twice_updates_the_same_user(
    auth_client: TestClient, github: FakeGitHub, db: Session
) -> None:
    sign_in(auth_client, github)
    sign_in(auth_client, github)

    assert len(db.scalars(select(User)).all()) == 1
    assert len(db.scalars(select(GithubToken)).all()) == 1


def test_callback_with_wrong_state_is_rejected(auth_client: TestClient, github: FakeGitHub) -> None:
    start_login(auth_client, github)

    response = auth_client.get("/api/auth/github/callback?code=good-code&state=forged")

    assert response.headers["location"] == "http://testserver/login?error=invalid_state"
    assert "mergelens_session" not in response.cookies


def test_callback_with_bad_code_is_rejected(auth_client: TestClient, github: FakeGitHub) -> None:
    state = start_login(auth_client, github)

    response = auth_client.get(f"/api/auth/github/callback?code=stolen&state={state}")

    assert response.headers["location"] == "http://testserver/login?error=github_rejected"


def test_cancel_on_github_returns_to_login(auth_client: TestClient) -> None:
    response = auth_client.get("/api/auth/github/callback?error=access_denied")

    assert response.headers["location"] == "http://testserver/login?error=access_denied"


def test_me_requires_sign_in(auth_client: TestClient) -> None:
    response = auth_client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_logout_ends_the_session(auth_client: TestClient, github: FakeGitHub) -> None:
    sign_in(auth_client, github)

    assert auth_client.post("/api/auth/logout").status_code == 204
    auth_client.cookies.clear()  # the browser drops the cookie the server deleted

    assert auth_client.get("/api/auth/me").status_code == 401


def _signed_in_user(db: Session, cipher: TokenCipher, expires_in: timedelta) -> User:
    user = User(github_id=1, login="someone")
    db.add(user)
    db.flush()
    db.add(
        GithubToken(
            user_id=user.id,
            access_token_encrypted=cipher.encrypt("ghu_old"),
            access_token_expires_at=datetime.now(UTC) + expires_in,
            refresh_token_encrypted=cipher.encrypt("ghr_old"),
        )
    )
    db.flush()
    return user


def test_fresh_token_is_used_as_is(db: Session, github: FakeGitHub) -> None:
    cipher = TokenCipher(TEST_SETTINGS.token_encryption_key.get_secret_value())
    user = _signed_in_user(db, cipher, expires_in=timedelta(hours=4))
    oauth = GitHubOAuthClient(TEST_SETTINGS, github.client())

    assert auth_service.get_access_token(db, user, oauth, cipher) == "ghu_old"
    assert github.requests == []


def test_expiring_token_is_refreshed(db: Session, github: FakeGitHub) -> None:
    cipher = TokenCipher(TEST_SETTINGS.token_encryption_key.get_secret_value())
    user = _signed_in_user(db, cipher, expires_in=timedelta(minutes=1))
    oauth = GitHubOAuthClient(TEST_SETTINGS, github.client())

    assert auth_service.get_access_token(db, user, oauth, cipher) == "ghu_test1"


def test_failed_refresh_signs_the_user_out(db: Session, github: FakeGitHub) -> None:
    cipher = TokenCipher(TEST_SETTINGS.token_encryption_key.get_secret_value())
    user = _signed_in_user(db, cipher, expires_in=timedelta(minutes=-1))
    github.revoked = True
    oauth = GitHubOAuthClient(TEST_SETTINGS, github.client())

    with pytest.raises(UnauthorizedError):
        auth_service.get_access_token(db, user, oauth, cipher)
    assert db.scalar(select(GithubToken)) is None


def test_cipher_round_trip_and_wrong_key() -> None:
    cipher = TokenCipher(Fernet.generate_key().decode())
    other = TokenCipher(Fernet.generate_key().decode())

    secret = cipher.encrypt("ghu_secret")
    assert cipher.decrypt(secret) == "ghu_secret"
    with pytest.raises(ValueError):
        other.decrypt(secret)

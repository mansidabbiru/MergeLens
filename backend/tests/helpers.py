"""Settings and sign-in steps shared by the tests that talk to the fake GitHub."""

from urllib.parse import parse_qs, urlparse

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from tests.fake_github import FakeGitHub

TEST_SETTINGS = Settings(
    github_client_id="Iv1.testclient",
    github_client_secret=SecretStr("test-secret"),
    github_app_slug="mergelens-test",
    token_encryption_key=SecretStr(Fernet.generate_key().decode()),
    frontend_url="http://testserver",
)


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

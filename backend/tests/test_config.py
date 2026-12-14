"""Production settings: the database URL Neon gives you works as-is, and a missing setting
stops the server at startup with a clear message."""

import pytest
from pydantic import SecretStr, ValidationError

from app.config import Settings

NEON = "postgresql://app:pw@ep-cool-name-123.eu-central-1.aws.neon.tech/neondb?sslmode=require"


def production(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "production",
        "frontend_url": "https://mergelens.vercel.app",
        "database_url": NEON,
        "cookie_secure": True,
        "github_client_id": "Iv1.abc",
        "github_client_secret": SecretStr("secret"),
        "github_app_slug": "mergelens",
        "token_encryption_key": SecretStr("key"),
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


@pytest.mark.parametrize("prefix", ["postgresql://", "postgres://"])
def test_a_plain_postgres_url_uses_psycopg(prefix: str) -> None:
    settings = production(database_url=NEON.replace("postgresql://", prefix))
    assert settings.database_url == NEON.replace("postgresql://", "postgresql+psycopg://")
    assert settings.database_url.endswith("?sslmode=require")


def test_a_complete_production_config_is_accepted() -> None:
    settings = production()
    assert settings.oauth_callback_url == ("https://mergelens.vercel.app/api/auth/github/callback")


def test_production_refuses_unsafe_or_missing_settings() -> None:
    with pytest.raises(ValidationError) as error:
        production(
            cookie_secure=False,
            frontend_url="http://localhost:5173",
            token_encryption_key=SecretStr(""),
        )
    message = str(error.value)
    assert "COOKIE_SECURE must be true" in message
    assert "FRONTEND_URL must start with https://" in message
    assert "TOKEN_ENCRYPTION_KEY is not set" in message


def test_development_needs_none_of_that() -> None:
    assert Settings(_env_file=None, environment="development").cookie_secure is False

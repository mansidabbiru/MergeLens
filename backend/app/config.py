"""Application settings, read from environment variables (and .env files in development)."""

from functools import lru_cache

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Reads the repo-root .env when run from backend/ (and backend/.env if you create one).
    # Real environment variables always win, which is how Docker and Render configure it.
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    app_name: str = "MergeLens"
    environment: str = "development"
    frontend_url: str = "http://localhost:5173"

    # Database. SQLAlchemy URL format: dialect+driver://user:password@host:port/database
    database_url: str = "postgresql+psycopg://mergelens:mergelens@localhost:5432/mergelens"
    sql_echo: bool = False  # True prints every SQL statement: handy when debugging queries

    # GitHub App (from its settings page on github.com). SecretStr hides the value in logs.
    github_client_id: str = ""
    github_client_secret: SecretStr = SecretStr("")
    github_app_slug: str = ""  # the app's URL name, used for the "install" link on Day 4
    github_web_url: str = "https://github.com"
    github_api_url: str = "https://api.github.com"

    # Fernet key that encrypts GitHub tokens before they are stored.
    token_encryption_key: SecretStr = SecretStr("")

    # Login session cookie. cookie_secure must be true in production (HTTPS only).
    session_cookie_name: str = "mergelens_session"
    session_ttl_days: int = 14
    cookie_secure: bool = False

    # AI review (Day 10): Google's Gemini API. With no key, reports load without the AI part.
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.8-flash"
    gemini_timeout_seconds: float = 45.0

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """Neon and Render hand out "postgresql://..." (or "postgres://...") URLs. SQLAlchemy
        would read those as the psycopg2 driver, which we do not install, so point them at
        psycopg 3. Query options such as ?sslmode=require are kept."""
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url.removeprefix(prefix)
        return url

    @model_validator(mode="after")
    def check_production(self) -> "Settings":
        """In production, refuse to start with a setting that would break sign-in or leak a
        session cookie over plain HTTP, and say which one, instead of failing later."""
        if self.environment != "production":
            return self
        problems = []
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true")
        if not self.frontend_url.startswith("https://"):
            problems.append("FRONTEND_URL must start with https://")
        if "localhost" in self.database_url:
            problems.append("DATABASE_URL still points at localhost")
        for name, value in [
            ("GITHUB_CLIENT_ID", self.github_client_id),
            ("GITHUB_CLIENT_SECRET", self.github_client_secret.get_secret_value()),
            ("GITHUB_APP_SLUG", self.github_app_slug),
            ("TOKEN_ENCRYPTION_KEY", self.token_encryption_key.get_secret_value()),
        ]:
            if not value:
                problems.append(f"{name} is not set")
        if problems:
            raise ValueError("Production settings are incomplete: " + "; ".join(problems))
        return self

    @property
    def oauth_callback_url(self) -> str:
        # The browser reaches the API through the frontend's /api proxy, so the callback
        # lives on the frontend's origin and the session cookie is first-party.
        return f"{self.frontend_url}/api/auth/github/callback"


@lru_cache
def get_settings() -> Settings:
    """Build Settings once and reuse it, so env vars are read a single time."""
    return Settings()

"""Application settings, read from environment variables (and a .env file in development)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "MergeLens"
    environment: str = "development"
    frontend_url: str = "http://localhost:5173"

    # Database. SQLAlchemy URL format: dialect+driver://user:password@host:port/database
    database_url: str = "postgresql+psycopg://mergelens:mergelens@localhost:5432/mergelens"
    sql_echo: bool = False  # True prints every SQL statement: handy when debugging queries


@lru_cache
def get_settings() -> Settings:
    """Build Settings once and reuse it, so env vars are read a single time."""
    return Settings()

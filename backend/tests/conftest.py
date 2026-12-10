"""Shared test fixtures.

Database tests run against a real Postgres database called `mergelens_test`, separate from
your development data. It is created automatically and migrated with Alembic, so the tests
also prove that the migrations work.
"""

import os
from collections.abc import Iterator

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from alembic import command
from app.api.deps import get_http_client
from app.config import get_settings
from app.db import get_db
from app.main import app
from tests.fake_github import FakeGitHub
from tests.helpers import TEST_SETTINGS

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://mergelens:mergelens@localhost:5432/mergelens_test",
)


def _create_database_if_missing(url: str) -> None:
    db_url = make_url(url)
    admin = create_engine(db_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            exists = conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": db_url.database},
            )
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{db_url.database}"'))
    except OperationalError as exc:
        pytest.exit(
            f"Cannot reach Postgres for tests ({exc.orig}). Start it with: docker compose up -d db",
            returncode=1,
        )
    finally:
        admin.dispose()


def alembic_config(url: str) -> Config:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    _create_database_if_missing(TEST_DATABASE_URL)
    config = alembic_config(TEST_DATABASE_URL)
    command.downgrade(config, "base")  # start from an empty database every run
    command.upgrade(config, "head")
    test_engine = create_engine(TEST_DATABASE_URL)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """A session whose changes are rolled back after each test, so tests never affect
    each other."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client() -> TestClient:
    """An API client that does not touch the database."""
    return TestClient(app)


@pytest.fixture
def db_client(db: Session) -> Iterator[TestClient]:
    """An API client whose requests use the test database session."""
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def github() -> FakeGitHub:
    return FakeGitHub()


@pytest.fixture
def auth_client(db: Session, github: FakeGitHub) -> Iterator[TestClient]:
    """An API client wired to the test database and the fake GitHub, with test settings."""
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS
    app.dependency_overrides[get_http_client] = github.client
    try:
        yield TestClient(app, follow_redirects=False)
    finally:
        app.dependency_overrides.clear()

"""Every error, whatever caused it, comes back as {"error": {"code", "message", "details"}}."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.errors import NotFoundError, RateLimitedError, register_error_handlers


@pytest.fixture
def error_client() -> TestClient:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/missing")
    def missing() -> None:
        raise NotFoundError("Repository not found")

    @app.get("/limited")
    def limited() -> None:
        raise RateLimitedError("GitHub rate limit reached", retry_after=60)

    @app.get("/items/{item_id}")
    def item(item_id: int) -> dict[str, int]:
        return {"id": item_id}

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    return TestClient(app, raise_server_exceptions=False)


def test_app_error_uses_standard_shape(error_client: TestClient) -> None:
    response = error_client.get("/missing")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "not_found", "message": "Repository not found", "details": {}}
    }


def test_rate_limit_sets_retry_after(error_client: TestClient) -> None:
    response = error_client.get("/limited")

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"
    assert response.json()["error"]["details"] == {"retry_after": 60}


def test_validation_error_lists_fields(error_client: TestClient) -> None:
    response = error_client.get("/items/not-a-number")

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"]["fields"][0]["location"] == ["path", "item_id"]


def test_unknown_route_uses_standard_shape(error_client: TestClient) -> None:
    response = error_client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_unexpected_error_hides_details(error_client: TestClient) -> None:
    response = error_client.get("/boom")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret" not in response.text

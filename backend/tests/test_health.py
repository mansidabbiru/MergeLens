from fastapi.testclient import TestClient


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "MergeLens"


def test_database_health_returns_ok(db_client: TestClient) -> None:
    response = db_client.get("/api/health/db")

    assert response.status_code == 200
    assert response.json() == {"database": "ok"}

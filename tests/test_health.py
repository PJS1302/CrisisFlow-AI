"""Phase 1 gate: API surface works end-to-end (no external services needed)."""

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_root_returns_service_index() -> None:
    res = client.get("/")
    assert res.status_code == 200
    body = res.json()
    assert body["app"] == "CrisisFlow AI"
    assert body["health"] == "/api/v1/health"
    assert body["docs"] == "/docs"


def test_health_reports_ok_with_sqlite() -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["environment"] == "test"
    assert "timestamp" in body


def test_openapi_schema_is_generated() -> None:
    res = client.get("/openapi.json")
    assert res.status_code == 200
    assert res.json()["info"]["title"] == "CrisisFlow AI"

from fastapi.testclient import TestClient

from app.main import app


def test_health_check() -> None:
    """Verify the /api/health endpoint reports ok status."""
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "Schedulix"
    assert payload["database"] == "ok"

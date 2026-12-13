from fastapi.testclient import TestClient

from app.core.config import Settings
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


def test_cors_origins_normalization_and_wildcard_exclusion() -> None:
    """Verify CORS parsing strips trailing slashes, adds FRONTEND_URL, and rejects '*'."""
    cfg = Settings(
        cors_origins="http://localhost:5173/, *, https://schedulix-web.onrender.com/",
        frontend_url="https://schedulix-web.onrender.com/",
    )
    assert cfg.cors_origin_list == [
        "http://localhost:5173",
        "https://schedulix-web.onrender.com",
    ]

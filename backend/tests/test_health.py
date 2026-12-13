from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import verify_password
from app.main import app, ensure_initial_admin
from app.models import User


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


def test_ensure_initial_admin_idempotent(db_session_factory) -> None:
    """Verify env-based initial admin bootstrap creates once and never overwrites."""
    cfg = Settings(
        schedulix_admin_email="bootstrap@schedulix.edu",
        schedulix_admin_name="Bootstrap Admin",
        schedulix_admin_password="Bootstrap#123",
    )
    created = ensure_initial_admin(db_factory=db_session_factory, cfg=cfg)
    assert created is True

    # Calling again with a different password must NOT overwrite the existing user
    cfg_second = Settings(
        schedulix_admin_email="bootstrap@schedulix.edu",
        schedulix_admin_name="Bootstrap Admin",
        schedulix_admin_password="DifferentPassword#456",
    )
    created_again = ensure_initial_admin(db_factory=db_session_factory, cfg=cfg_second)
    assert created_again is False

    with db_session_factory() as db:
        user = db.query(User).filter(User.email == "bootstrap@schedulix.edu").first()
        assert user is not None
        assert user.role == "admin"
        assert verify_password("Bootstrap#123", user.password_hash)

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "schedulix.db"


def _resolve_sqlite_url(raw_url: str) -> str:
    """Resolve relative SQLite file paths against the backend directory for stability."""
    if not raw_url.startswith("sqlite:///"):
        return raw_url
    raw_path = raw_url[len("sqlite:///"):]
    if raw_path == ":memory:" or raw_path.startswith("file:"):
        return raw_url
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = (BACKEND_DIR / candidate).resolve()
    return f"sqlite:///{candidate.as_posix()}"


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or defaults."""

    app_name: str = "Schedulix"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = True

    # Persistent local SQLite database inside backend/data/schedulix.db
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_url: str = ""

    solver_time_limit_seconds: int = 30

    # Authentication / JWT-style signed token settings
    auth_secret_key: str = "schedulix-local-dev-secret-change-in-production"
    auth_token_expire_minutes: int = 60 * 12

    # Local-only demo faculty password loaded from .env (never commit real passwords)
    demo_faculty_password: str = ""

    # Optional initial admin bootstrap for headless environments (creates only if missing)
    schedulix_admin_email: str = ""
    schedulix_admin_name: str = "System Administrator"
    schedulix_admin_password: str = ""

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), str(BACKEND_DIR.parent / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_database_url(self) -> str:
        """Return an absolute SQLite URL (or non-SQLite URL unchanged)."""
        return _resolve_sqlite_url(self.database_url)

    @property
    def sqlite_db_path(self) -> Path | None:
        """Return the resolved filesystem Path when using a file-backed SQLite database."""
        url = self.resolved_database_url
        if not url.startswith("sqlite:///"):
            return None
        raw_path = url[len("sqlite:///"):]
        if raw_path == ":memory:" or raw_path.startswith("file:"):
            return None
        return Path(raw_path)

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse normalized CORS origins, disallowing wildcards alongside credentials."""
        raw_items = list(self.cors_origins.split(","))
        if self.frontend_url:
            raw_items.append(self.frontend_url)
        origins: List[str] = []
        for item in raw_items:
            normalized = item.strip().rstrip("/")
            if not normalized or normalized == "*":
                continue
            if normalized not in origins:
                origins.append(normalized)
        return origins


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()

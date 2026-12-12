from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or defaults."""

    app_name: str = "Schedulix"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = True

    # SQLite default; extensible to PostgreSQL via postgresql+psycopg://...
    database_url: str = "sqlite:///./schedulix.db"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    solver_time_limit_seconds: int = 30
    optimization_time_limit_seconds: int = 20

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()

from contextlib import asynccontextmanager
import os

from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.api import (
    admin_requests,
    analytics,
    auth,
    batches,
    conflicts,
    departments,
    exports,
    faculty,
    faculty_portal,
    imports,
    institution,
    rooms,
    scheduling,
    student,
    subjects,
    timetable,
)
from app.core.config import BACKEND_DIR, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.database.session import engine

settings = get_settings()
logger = setup_logging(settings.debug)


def ensure_database_schema() -> None:
    """Apply Alembic migrations idempotently at runtime when schema is uninitialized or behind head."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    has_alembic = "alembic_version" in tables
    has_core_tables = {"departments", "users"}.issubset(tables)
    if not has_alembic and has_core_tables:
        logger.info("Existing schema detected without alembic_version; skipping migration.")
        return

    alembic_ini = BACKEND_DIR / "alembic.ini"
    if not alembic_ini.exists():
        logger.warning("alembic.ini not found at %s; skipping auto-migration.", alembic_ini)
        return

    cfg = AlembicConfig(str(alembic_ini))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", settings.resolved_database_url)
    command.upgrade(cfg, "head")
    logger.info("Database schema verified at Alembic head.")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database migrations safely on non-test application startup."""
    if not os.getenv("PYTEST_CURRENT_TEST"):
        try:
            ensure_database_schema()
        except Exception as exc:  # pragma: no cover
            logger.exception("Failed to initialize database schema on startup: %s", exc)
    yield


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    app = FastAPI(
        title="Schedulix API",
        description="Intelligent Academic Timetable & Room Conflict Resolution Engine",
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(auth.router)
    app.include_router(student.router)
    app.include_router(faculty_portal.router)
    app.include_router(admin_requests.router)
    app.include_router(institution.router)
    app.include_router(departments.router)
    app.include_router(batches.router)
    app.include_router(subjects.router)
    app.include_router(faculty.router)
    app.include_router(rooms.router)
    app.include_router(imports.router)
    app.include_router(scheduling.router)
    app.include_router(timetable.router)
    app.include_router(conflicts.router)
    app.include_router(exports.router)
    app.include_router(analytics.router)

    @app.get("/api/health", tags=["Health"])
    def health_check() -> dict:
        """Verify service, database connectivity, and core schema readiness."""
        db_status = "ok"
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            tables = set(inspect(engine).get_table_names())
            if not {"departments", "users"}.issubset(tables):
                db_status = "schema_missing"
        except Exception as exc:  # pragma: no cover
            db_status = f"error: {exc}"
        return {
            "status": "ok" if db_status == "ok" else "degraded",
            "service": settings.app_name,
            "version": settings.app_version,
            "database": db_status,
        }

    return app


app = create_app()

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
from app.core.security import hash_password
from app.database.session import SessionLocal, engine
from app.models import User
from app.services.audit_service import record_audit_log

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


def ensure_initial_admin(db_factory=SessionLocal, cfg=None) -> bool:
    """Create initial admin account from env vars if configured and missing (never overwrites)."""
    active_cfg = cfg or get_settings()
    norm_email = active_cfg.schedulix_admin_email.strip().lower()
    password = active_cfg.schedulix_admin_password
    if not norm_email or "@" not in norm_email or len(password) < 6:
        return False

    with db_factory() as db:
        existing = db.query(User).filter(User.email == norm_email).first()
        if existing is not None:
            return False
        user = User(
            email=norm_email,
            full_name=active_cfg.schedulix_admin_name.strip() or "System Administrator",
            password_hash=hash_password(password),
            role="admin",
            faculty_id=None,
            is_active=True,
        )
        db.add(user)
        db.flush()
        record_audit_log(
            db,
            entity_type="user",
            entity_id=user.id,
            action="admin_bootstrap",
            actor="startup",
            summary=f"Bootstrapped initial administrator account {norm_email}",
        )
        db.commit()
        logger.info("Bootstrapped initial administrator account for %s.", norm_email)
        return True


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database migrations safely on non-test application startup."""
    if not os.getenv("PYTEST_CURRENT_TEST"):
        try:
            ensure_database_schema()
            ensure_initial_admin()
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

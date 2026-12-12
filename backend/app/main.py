from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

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
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.database.session import engine

settings = get_settings()
logger = setup_logging(settings.debug)


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    app = FastAPI(
        title="Schedulix API",
        description="Intelligent Academic Timetable & Room Conflict Resolution Engine",
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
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
        """Verify service and database connectivity."""
        db_status = "ok"
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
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

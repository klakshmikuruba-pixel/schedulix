"""Idempotently ensure all 8 semesters (1-8) exist for every academic year in SQLite."""
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import SessionLocal  # noqa: E402
from app.models import AcademicYear  # noqa: E402
from app.services.audit_service import (  # noqa: E402
    ensure_semesters_for_academic_year,
    get_or_create_active_config,
    record_audit_log,
)


def seed_all_semesters() -> None:
    db = SessionLocal()
    try:
        get_or_create_active_config(db)
        years = db.query(AcademicYear).order_by(AcademicYear.id.asc()).all()
        for year in years:
            before_count = len(year.semesters)
            sems = ensure_semesters_for_academic_year(db, year.id)
            added = len(sems) - before_count
            if added > 0:
                record_audit_log(
                    db,
                    entity_type="semester",
                    entity_id=year.id,
                    action="seed_semesters",
                    actor="cli",
                    summary=f"Seeded {added} missing semester(s) for academic year {year.name}",
                )
            print(f"AcademicYear '{year.name}' (id={year.id}): {len(sems)} semester(s) present (added {added}).")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed_all_semesters()

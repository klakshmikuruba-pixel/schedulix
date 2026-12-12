from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models import AcademicYear, AuditLog, InstitutionalConfiguration, Semester


def record_audit_log(
    db: Session,
    entity_type: str,
    entity_id: Any,
    action: str,
    summary: str,
    details: Optional[Dict[str, Any]] = None,
    actor: str = "admin",
) -> AuditLog:
    """Persist an audit trail record in the current transaction."""
    log = AuditLog(
        entity_type=entity_type,
        entity_id=str(entity_id),
        action=action,
        actor=actor,
        summary=summary,
        details=details or {},
    )
    db.add(log)
    return log


def get_or_create_active_config(db: Session) -> InstitutionalConfiguration:
    """Return the active institutional configuration, creating a sensible default if missing."""
    config = (
        db.query(InstitutionalConfiguration)
        .filter(InstitutionalConfiguration.is_active.is_(True))
        .order_by(InstitutionalConfiguration.id.asc())
        .first()
    )
    if config is not None:
        return config

    # Ensure at least one AcademicYear and Semester exist for convenience
    year = db.query(AcademicYear).order_by(AcademicYear.id.asc()).first()
    if year is None:
        year = AcademicYear(name="2026-2027", is_current=True, status="active")
        db.add(year)
        db.flush()

    semester = (
        db.query(Semester)
        .filter(Semester.academic_year_id == year.id)
        .order_by(Semester.id.asc())
        .first()
    )
    if semester is None:
        semester = Semester(
            academic_year_id=year.id,
            name="Odd Semester 2026",
            semester_number=3,
            is_current=True,
            status="active",
        )
        db.add(semester)
        db.flush()

    config = InstitutionalConfiguration(
        institution_name="Schedulix Institute of Technology",
        working_days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
        start_time="09:00",
        end_time="17:00",
        slot_duration_minutes=60,
        lunch_break_start="13:00",
        lunch_break_end="14:00",
        other_breaks=[],
        holidays=[],
        academic_year_id=year.id,
        semester_id=semester.id,
        timezone="Asia/Kolkata",
        is_active=True,
    )
    db.add(config)
    db.commit()
    db.refresh(config)
    return config

from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models import AcademicYear, AuditLog, InstitutionalConfiguration, Semester

STANDARD_SEMESTERS: List[Tuple[int, str]] = [
    (1, "1st Semester – Odd"),
    (2, "2nd Semester – Even"),
    (3, "3rd Semester – Odd"),
    (4, "4th Semester – Even"),
    (5, "5th Semester – Odd"),
    (6, "6th Semester – Even"),
    (7, "7th Semester – Odd"),
    (8, "8th Semester – Even"),
]


def ensure_semesters_for_academic_year(
    db: Session, academic_year_id: int, default_current_number: Optional[int] = None
) -> List[Semester]:
    """
    Idempotently ensure semesters 1-8 exist for the given academic year.
    Preserves any existing semester records (including their IDs, names, and is_current flags)
    and does not force any semester as current unless default_current_number is explicitly given.
    """
    existing = (
        db.query(Semester)
        .filter(Semester.academic_year_id == academic_year_id)
        .all()
    )
    by_number = {s.semester_number: s for s in existing}
    has_any_current = any(s.is_current for s in existing)

    created_any = False
    for sem_num, sem_name in STANDARD_SEMESTERS:
        if sem_num in by_number:
            continue
        is_curr = (
            default_current_number is not None
            and (not has_any_current)
            and (sem_num == default_current_number)
        )
        if is_curr:
            has_any_current = True
        sem = Semester(
            academic_year_id=academic_year_id,
            name=sem_name,
            semester_number=sem_num,
            is_current=is_curr,
            status="active",
        )
        db.add(sem)
        created_any = True

    if created_any:
        db.flush()

    return (
        db.query(Semester)
        .filter(Semester.academic_year_id == academic_year_id)
        .order_by(Semester.semester_number.asc(), Semester.id.asc())
        .all()
    )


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

    semesters = ensure_semesters_for_academic_year(db, year.id)
    semester = next((s for s in semesters if s.is_current), semesters[0])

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

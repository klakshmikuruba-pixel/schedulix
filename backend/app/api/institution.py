from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.auth import require_admin
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.database.session import get_db
from app.models import AcademicYear, AuditLog, Batch, InstitutionalConfiguration, Semester, Subject
from app.schemas.common import DeleteResponse
from app.schemas.conflicts import AuditLogRead
from app.schemas.institution import (
    AcademicYearCreate,
    AcademicYearRead,
    AcademicYearUpdate,
    InstitutionalConfigRead,
    InstitutionalConfigUpdate,
    SemesterCreate,
    SemesterRead,
    SemesterUpdate,
)
from app.services.audit_service import (
    ensure_semesters_for_academic_year,
    get_or_create_active_config,
    record_audit_log,
)
from app.utils.time_utils import parse_time_minutes

router = APIRouter(
    prefix="/api",
    tags=["Institution & Configuration"],
    dependencies=[Depends(require_admin)],
)


@router.get("/academic-years", response_model=List[AcademicYearRead])
def list_academic_years(db: Session = Depends(get_db)) -> List[AcademicYear]:
    get_or_create_active_config(db)
    return db.query(AcademicYear).order_by(AcademicYear.name.desc()).all()


@router.post("/academic-years", response_model=AcademicYearRead, status_code=status.HTTP_201_CREATED)
def create_academic_year(payload: AcademicYearCreate, db: Session = Depends(get_db)) -> AcademicYear:
    existing = db.query(AcademicYear).filter(AcademicYear.name == payload.name.strip()).first()
    if existing:
        raise ConflictError(f"Academic year '{payload.name}' already exists.")
    if payload.is_current:
        db.query(AcademicYear).update({AcademicYear.is_current: False})
    year = AcademicYear(
        name=payload.name.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_current=payload.is_current,
        status=payload.status,
    )
    db.add(year)
    db.flush()
    ensure_semesters_for_academic_year(db, year.id)
    record_audit_log(db, "academic_year", year.id, "create", f"Created academic year {year.name}")
    db.commit()
    db.refresh(year)
    return year


@router.post("/academic-years/{year_id}/seed-semesters", response_model=List[SemesterRead])
def seed_year_semesters(year_id: int, db: Session = Depends(get_db)) -> List[Semester]:
    """Idempotently ensure semesters 1-8 exist for the specified academic year."""
    year = db.get(AcademicYear, year_id)
    if not year:
        raise NotFoundError("AcademicYear", year_id)
    sems = ensure_semesters_for_academic_year(db, year.id)
    record_audit_log(
        db,
        "semester",
        year.id,
        "seed",
        f"Ensured semesters 1-8 for academic year {year.name}",
    )
    db.commit()
    return sems


@router.put("/academic-years/{year_id}", response_model=AcademicYearRead)
def update_academic_year(
    year_id: int, payload: AcademicYearUpdate, db: Session = Depends(get_db)
) -> AcademicYear:
    year = db.get(AcademicYear, year_id)
    if not year:
        raise NotFoundError("AcademicYear", year_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("is_current"):
        db.query(AcademicYear).filter(AcademicYear.id != year_id).update({AcademicYear.is_current: False})
    for k, v in data.items():
        setattr(year, k, v)
    db.commit()
    db.refresh(year)
    return year


@router.delete("/academic-years/{year_id}", response_model=DeleteResponse)
def delete_academic_year(year_id: int, db: Session = Depends(get_db)) -> DeleteResponse:
    year = db.get(AcademicYear, year_id)
    if not year:
        raise NotFoundError("AcademicYear", year_id)
    batch_count = db.query(Batch).filter(Batch.academic_year_id == year_id).count()
    if batch_count:
        raise ConflictError(
            f"Cannot delete academic year '{year.name}' because {batch_count} batch(es) reference it."
        )
    db.delete(year)
    db.commit()
    return DeleteResponse(deleted=True, id=year_id, message="Academic year deleted.")


@router.get("/semesters", response_model=List[SemesterRead])
def list_semesters(
    academic_year_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[Semester]:
    get_or_create_active_config(db)
    query = db.query(Semester)
    if academic_year_id is not None:
        query = query.filter(Semester.academic_year_id == academic_year_id)
    return query.order_by(Semester.semester_number.asc(), Semester.id.asc()).all()


@router.post("/semesters", response_model=SemesterRead, status_code=status.HTTP_201_CREATED)
def create_semester(payload: SemesterCreate, db: Session = Depends(get_db)) -> Semester:
    year = db.get(AcademicYear, payload.academic_year_id)
    if not year:
        raise NotFoundError("AcademicYear", payload.academic_year_id)
    dup = (
        db.query(Semester)
        .filter(
            Semester.academic_year_id == payload.academic_year_id,
            Semester.name == payload.name.strip(),
        )
        .first()
    )
    if dup:
        raise ConflictError(f"Semester '{payload.name}' already exists in '{year.name}'.")
    dup_num = (
        db.query(Semester)
        .filter(
            Semester.academic_year_id == payload.academic_year_id,
            Semester.semester_number == payload.semester_number,
        )
        .first()
    )
    if dup_num:
        raise ConflictError(
            f"Semester number {payload.semester_number} already exists in '{year.name}' ('{dup_num.name}')."
        )
    if payload.is_current:
        db.query(Semester).update({Semester.is_current: False})
    sem = Semester(
        academic_year_id=payload.academic_year_id,
        name=payload.name.strip(),
        semester_number=payload.semester_number,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_current=payload.is_current,
        status=payload.status,
    )
    db.add(sem)
    db.flush()
    record_audit_log(db, "semester", sem.id, "create", f"Created semester {sem.name}")
    db.commit()
    db.refresh(sem)
    return sem


@router.put("/semesters/{semester_id}", response_model=SemesterRead)
def update_semester(
    semester_id: int, payload: SemesterUpdate, db: Session = Depends(get_db)
) -> Semester:
    sem = db.get(Semester, semester_id)
    if not sem:
        raise NotFoundError("Semester", semester_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("is_current"):
        db.query(Semester).filter(Semester.id != semester_id).update({Semester.is_current: False})
    for k, v in data.items():
        setattr(sem, k, v)
    db.commit()
    db.refresh(sem)
    return sem


@router.delete("/semesters/{semester_id}", response_model=DeleteResponse)
def delete_semester(semester_id: int, db: Session = Depends(get_db)) -> DeleteResponse:
    sem = db.get(Semester, semester_id)
    if not sem:
        raise NotFoundError("Semester", semester_id)
    batch_count = db.query(Batch).filter(Batch.semester_id == semester_id).count()
    subject_count = db.query(Subject).filter(Subject.semester_id == semester_id).count()
    if batch_count or subject_count:
        raise ConflictError(
            f"Cannot delete semester '{sem.name}' because {batch_count} batch(es) and {subject_count} subject(s) reference it."
        )
    db.delete(sem)
    db.commit()
    return DeleteResponse(deleted=True, id=semester_id, message="Semester deleted.")


@router.get("/configuration", response_model=InstitutionalConfigRead)
def get_configuration(db: Session = Depends(get_db)) -> InstitutionalConfiguration:
    return get_or_create_active_config(db)


@router.put("/configuration", response_model=InstitutionalConfigRead)
def update_configuration(
    payload: InstitutionalConfigUpdate, db: Session = Depends(get_db)
) -> InstitutionalConfiguration:
    config = get_or_create_active_config(db)
    data = payload.model_dump(exclude_unset=True)

    new_start = data.get("start_time", config.start_time)
    new_end = data.get("end_time", config.end_time)
    if parse_time_minutes(new_start) >= parse_time_minutes(new_end):
        raise ValidationDomainError("Working end_time must be after start_time.")

    lunch_start = data.get("lunch_break_start", config.lunch_break_start)
    lunch_end = data.get("lunch_break_end", config.lunch_break_end)
    if lunch_start and lunch_end and parse_time_minutes(lunch_start) >= parse_time_minutes(lunch_end):
        raise ValidationDomainError("Lunch break end time must be after start time.")

    for key, value in data.items():
        setattr(config, key, value)

    record_audit_log(
        db,
        "configuration",
        config.id,
        "update",
        "Updated institutional scheduling configuration",
    )
    db.commit()
    db.refresh(config)
    return config


@router.get("/audit-logs", response_model=List[AuditLogRead])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=250),
    entity_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AuditLog]:
    query = db.query(AuditLog)
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    return query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()

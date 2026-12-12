from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.auth import require_admin
from app.core.exceptions import ConflictError, NotFoundError
from app.database.session import get_db
from app.models import AcademicYear, Batch, Department, Semester, TimetableSession
from app.schemas.academic import BatchCreate, BatchRead, BatchUpdate
from app.schemas.common import DeleteResponse
from app.services.audit_service import record_audit_log

router = APIRouter(
    prefix="/api/batches",
    tags=["Batches"],
    dependencies=[Depends(require_admin)],
)


def _to_batch_read(batch: Batch) -> BatchRead:
    return BatchRead(
        id=batch.id,
        name=batch.name,
        department_id=batch.department_id,
        academic_year_id=batch.academic_year_id,
        semester_id=batch.semester_id,
        section=batch.section,
        student_count=batch.student_count,
        status=batch.status,
        department_name=batch.department.name if batch.department else None,
        department_code=batch.department.code if batch.department else None,
        academic_year_name=batch.academic_year.name if batch.academic_year else None,
        semester_name=batch.semester.name if batch.semester else None,
        semester_number=batch.semester.semester_number if batch.semester else None,
        created_at=batch.created_at,
        updated_at=batch.updated_at,
    )


@router.get("", response_model=List[BatchRead])
def list_batches(
    department_id: Optional[int] = Query(default=None),
    academic_year_id: Optional[int] = Query(default=None),
    semester_id: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[BatchRead]:
    query = db.query(Batch).options(
        joinedload(Batch.department),
        joinedload(Batch.academic_year),
        joinedload(Batch.semester),
    )
    if department_id is not None:
        query = query.filter(Batch.department_id == department_id)
    if academic_year_id is not None:
        query = query.filter(Batch.academic_year_id == academic_year_id)
    if semester_id is not None:
        query = query.filter(Batch.semester_id == semester_id)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(or_(Batch.name.ilike(pattern), Batch.section.ilike(pattern)))
    rows = query.order_by(Batch.name.asc()).all()
    return [_to_batch_read(b) for b in rows]


@router.get("/{batch_id}", response_model=BatchRead)
def get_batch(batch_id: int, db: Session = Depends(get_db)) -> BatchRead:
    batch = (
        db.query(Batch)
        .options(
            joinedload(Batch.department),
            joinedload(Batch.academic_year),
            joinedload(Batch.semester),
        )
        .filter(Batch.id == batch_id)
        .first()
    )
    if not batch:
        raise NotFoundError("Batch", batch_id)
    return _to_batch_read(batch)


@router.post("", response_model=BatchRead, status_code=status.HTTP_201_CREATED)
def create_batch(payload: BatchCreate, db: Session = Depends(get_db)) -> BatchRead:
    if not db.get(Department, payload.department_id):
        raise NotFoundError("Department", payload.department_id)
    if not db.get(AcademicYear, payload.academic_year_id):
        raise NotFoundError("AcademicYear", payload.academic_year_id)
    if not db.get(Semester, payload.semester_id):
        raise NotFoundError("Semester", payload.semester_id)

    name = payload.name.strip()
    section = payload.section.strip().upper()
    if db.query(Batch).filter(Batch.name == name).first():
        raise ConflictError(f"Batch with name '{name}' already exists.")

    dup_combo = (
        db.query(Batch)
        .filter(
            Batch.department_id == payload.department_id,
            Batch.academic_year_id == payload.academic_year_id,
            Batch.semester_id == payload.semester_id,
            Batch.section == section,
        )
        .first()
    )
    if dup_combo:
        raise ConflictError(
            f"Section '{section}' already exists for this department, academic year, and semester."
        )

    batch = Batch(
        name=name,
        department_id=payload.department_id,
        academic_year_id=payload.academic_year_id,
        semester_id=payload.semester_id,
        section=section,
        student_count=payload.student_count,
        status=payload.status,
    )
    db.add(batch)
    db.flush()
    record_audit_log(db, "batch", batch.id, "create", f"Created batch {batch.name}")
    db.commit()
    return get_batch(batch.id, db)


@router.put("/{batch_id}", response_model=BatchRead)
def update_batch(batch_id: int, payload: BatchUpdate, db: Session = Depends(get_db)) -> BatchRead:
    batch = db.get(Batch, batch_id)
    if not batch:
        raise NotFoundError("Batch", batch_id)

    data = payload.model_dump(exclude_unset=True)
    if "department_id" in data and not db.get(Department, data["department_id"]):
        raise NotFoundError("Department", data["department_id"])
    if "academic_year_id" in data and not db.get(AcademicYear, data["academic_year_id"]):
        raise NotFoundError("AcademicYear", data["academic_year_id"])
    if "semester_id" in data and not db.get(Semester, data["semester_id"]):
        raise NotFoundError("Semester", data["semester_id"])

    if "name" in data and data["name"]:
        data["name"] = data["name"].strip()
        dup = db.query(Batch).filter(Batch.name == data["name"], Batch.id != batch_id).first()
        if dup:
            raise ConflictError(f"Batch name '{data['name']}' already exists.")
    if "section" in data and data["section"]:
        data["section"] = data["section"].strip().upper()

    new_dept = data.get("department_id", batch.department_id)
    new_year = data.get("academic_year_id", batch.academic_year_id)
    new_sem = data.get("semester_id", batch.semester_id)
    new_sec = data.get("section", batch.section)
    dup_combo = (
        db.query(Batch)
        .filter(
            Batch.department_id == new_dept,
            Batch.academic_year_id == new_year,
            Batch.semester_id == new_sem,
            Batch.section == new_sec,
            Batch.id != batch_id,
        )
        .first()
    )
    if dup_combo:
        raise ConflictError(
            f"Section '{new_sec}' already exists for this department, academic year, and semester."
        )

    for k, v in data.items():
        setattr(batch, k, v)
    record_audit_log(db, "batch", batch.id, "update", f"Updated batch {batch.name}")
    db.commit()
    return get_batch(batch_id, db)


@router.delete("/{batch_id}", response_model=DeleteResponse)
def delete_batch(batch_id: int, db: Session = Depends(get_db)) -> DeleteResponse:
    batch = db.get(Batch, batch_id)
    if not batch:
        raise NotFoundError("Batch", batch_id)
    session_count = db.query(TimetableSession).filter(TimetableSession.batch_id == batch_id).count()
    if session_count:
        raise ConflictError(
            f"Cannot delete batch '{batch.name}' because it has {session_count} scheduled timetable session(s)."
        )
    name = batch.name
    db.delete(batch)
    record_audit_log(db, "batch", batch_id, "delete", f"Deleted batch {name}")
    db.commit()
    return DeleteResponse(deleted=True, id=batch_id, message=f"Batch '{name}' deleted.")

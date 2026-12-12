from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.auth import require_admin
from app.core.exceptions import ConflictError, NotFoundError
from app.database.session import get_db
from app.models import Batch, Department, Faculty, Subject
from app.schemas.common import DeleteResponse
from app.schemas.institution import DepartmentCreate, DepartmentRead, DepartmentUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(
    prefix="/api/departments",
    tags=["Departments"],
    dependencies=[Depends(require_admin)],
)


@router.get("", response_model=List[DepartmentRead])
def list_departments(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> List[Department]:
    query = db.query(Department)
    if status_filter:
        query = query.filter(Department.status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(or_(Department.name.ilike(pattern), Department.code.ilike(pattern)))
    return query.order_by(Department.code.asc()).all()


@router.get("/{department_id}", response_model=DepartmentRead)
def get_department(department_id: int, db: Session = Depends(get_db)) -> Department:
    dept = db.get(Department, department_id)
    if not dept:
        raise NotFoundError("Department", department_id)
    return dept


@router.post("", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db)) -> Department:
    code = payload.code.strip().upper()
    name = payload.name.strip()
    existing = (
        db.query(Department)
        .filter(or_(Department.code == code, Department.name == name))
        .first()
    )
    if existing:
        raise ConflictError(
            f"A department with code '{code}' or name '{name}' already exists."
        )
    dept = Department(
        name=name,
        code=code,
        description=payload.description,
        status=payload.status,
    )
    db.add(dept)
    db.flush()
    record_audit_log(db, "department", dept.id, "create", f"Created department {dept.code} - {dept.name}")
    db.commit()
    db.refresh(dept)
    return dept


@router.put("/{department_id}", response_model=DepartmentRead)
def update_department(
    department_id: int, payload: DepartmentUpdate, db: Session = Depends(get_db)
) -> Department:
    dept = db.get(Department, department_id)
    if not dept:
        raise NotFoundError("Department", department_id)

    data = payload.model_dump(exclude_unset=True)
    if "code" in data and data["code"]:
        data["code"] = data["code"].strip().upper()
        dup = (
            db.query(Department)
            .filter(Department.code == data["code"], Department.id != department_id)
            .first()
        )
        if dup:
            raise ConflictError(f"Department code '{data['code']}' is already in use.")
    if "name" in data and data["name"]:
        data["name"] = data["name"].strip()
        dup = (
            db.query(Department)
            .filter(Department.name == data["name"], Department.id != department_id)
            .first()
        )
        if dup:
            raise ConflictError(f"Department name '{data['name']}' is already in use.")

    for key, value in data.items():
        setattr(dept, key, value)

    record_audit_log(db, "department", dept.id, "update", f"Updated department {dept.code}")
    db.commit()
    db.refresh(dept)
    return dept


@router.delete("/{department_id}", response_model=DeleteResponse)
def delete_department(department_id: int, db: Session = Depends(get_db)) -> DeleteResponse:
    dept = db.get(Department, department_id)
    if not dept:
        raise NotFoundError("Department", department_id)

    batch_count = db.query(Batch).filter(Batch.department_id == department_id).count()
    subject_count = db.query(Subject).filter(Subject.department_id == department_id).count()
    faculty_count = db.query(Faculty).filter(Faculty.department_id == department_id).count()
    if batch_count or subject_count or faculty_count:
        raise ConflictError(
            f"Cannot delete department '{dept.name}' ({dept.code}) because it has "
            f"{batch_count} batch(es), {subject_count} subject(s), and {faculty_count} faculty member(s). "
            "Remove or reassign linked records first.",
            details={
                "batches": batch_count,
                "subjects": subject_count,
                "faculty": faculty_count,
            },
        )

    code = dept.code
    db.delete(dept)
    record_audit_log(db, "department", department_id, "delete", f"Deleted department {code}")
    db.commit()
    return DeleteResponse(deleted=True, id=department_id, message=f"Department '{code}' deleted.")

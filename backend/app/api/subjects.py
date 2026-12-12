from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.auth import require_admin
from app.core.exceptions import ConflictError, NotFoundError
from app.database.session import get_db
from app.models import (
    Department,
    Faculty,
    FacultySubjectQualification,
    Semester,
    Subject,
    TimetableSession,
)
from app.schemas.academic import (
    QualifiedFacultySummary,
    SubjectCreate,
    SubjectRead,
    SubjectUpdate,
)
from app.schemas.common import DeleteResponse
from app.services.audit_service import get_or_create_active_config, record_audit_log

router = APIRouter(
    prefix="/api/subjects",
    tags=["Subjects"],
    dependencies=[Depends(require_admin)],
)


def _to_subject_read(subject: Subject) -> SubjectRead:
    qual_faculty = [
        QualifiedFacultySummary(id=q.faculty.id, name=q.faculty.name, email=q.faculty.email)
        for q in subject.qualifications
        if q.faculty is not None
    ]
    return SubjectRead(
        id=subject.id,
        code=subject.code,
        name=subject.name,
        department_id=subject.department_id,
        semester_id=subject.semester_id,
        semester_number=subject.semester_number,
        subject_type=subject.subject_type,
        weekly_lecture_hours=subject.weekly_lecture_hours,
        weekly_laboratory_hours=subject.weekly_laboratory_hours,
        lecture_duration=subject.lecture_duration,
        laboratory_duration=subject.laboratory_duration,
        required_room_type=subject.required_room_type,
        required_lab_room_type=subject.required_lab_room_type,
        equipment_requirements=subject.equipment_requirements or [],
        is_demanding=subject.is_demanding,
        department_name=subject.department.name if subject.department else None,
        semester_name=subject.semester.name if subject.semester else None,
        qualified_faculty_ids=[f.id for f in qual_faculty],
        qualified_faculty=qual_faculty,
        created_at=subject.created_at,
        updated_at=subject.updated_at,
    )


def _sync_subject_faculty(db: Session, subject_id: int, faculty_ids: List[int]) -> None:
    db.query(FacultySubjectQualification).filter(
        FacultySubjectQualification.subject_id == subject_id
    ).delete()
    for fid in sorted(set(faculty_ids)):
        fac = db.get(Faculty, fid)
        if not fac:
            raise NotFoundError("Faculty", fid)
        db.add(FacultySubjectQualification(faculty_id=fid, subject_id=subject_id))


@router.get("", response_model=List[SubjectRead])
def list_subjects(
    department_id: Optional[int] = Query(default=None),
    semester_id: Optional[int] = Query(default=None),
    semester_number: Optional[int] = Query(default=None),
    subject_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[SubjectRead]:
    query = db.query(Subject).options(
        joinedload(Subject.department),
        joinedload(Subject.semester),
        joinedload(Subject.qualifications).joinedload(FacultySubjectQualification.faculty),
    )
    if department_id is not None:
        query = query.filter(Subject.department_id == department_id)
    if semester_id is not None:
        query = query.filter(Subject.semester_id == semester_id)
    if semester_number is not None:
        query = query.filter(Subject.semester_number == semester_number)
    if subject_type:
        query = query.filter(Subject.subject_type == subject_type)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(or_(Subject.code.ilike(pattern), Subject.name.ilike(pattern)))
    rows = query.order_by(Subject.code.asc()).all()
    return [_to_subject_read(s) for s in rows]


@router.get("/{subject_id}", response_model=SubjectRead)
def get_subject(subject_id: int, db: Session = Depends(get_db)) -> SubjectRead:
    subject = (
        db.query(Subject)
        .options(
            joinedload(Subject.department),
            joinedload(Subject.semester),
            joinedload(Subject.qualifications).joinedload(FacultySubjectQualification.faculty),
        )
        .filter(Subject.id == subject_id)
        .first()
    )
    if not subject:
        raise NotFoundError("Subject", subject_id)
    return _to_subject_read(subject)


@router.post("", response_model=SubjectRead, status_code=status.HTTP_201_CREATED)
def create_subject(payload: SubjectCreate, db: Session = Depends(get_db)) -> SubjectRead:
    if not db.get(Department, payload.department_id):
        raise NotFoundError("Department", payload.department_id)
    sem_id = payload.semester_id
    sem_num = payload.semester_number
    if sem_id is not None:
        sem = db.get(Semester, sem_id)
        if not sem:
            raise NotFoundError("Semester", sem_id)
        sem_num = sem.semester_number
    else:
        config = get_or_create_active_config(db)
        matched_sem = (
            db.query(Semester)
            .filter(
                Semester.semester_number == sem_num,
                *(
                    [Semester.academic_year_id == config.academic_year_id]
                    if config.academic_year_id
                    else []
                ),
            )
            .order_by(Semester.id.asc())
            .first()
        )
        if matched_sem:
            sem_id = matched_sem.id

    code = payload.code.strip().upper()
    if db.query(Subject).filter(Subject.code == code).first():
        raise ConflictError(f"Subject with code '{code}' already exists.")

    subject = Subject(
        code=code,
        name=payload.name.strip(),
        department_id=payload.department_id,
        semester_id=sem_id,
        semester_number=sem_num,
        subject_type=payload.subject_type,
        weekly_lecture_hours=payload.weekly_lecture_hours,
        weekly_laboratory_hours=payload.weekly_laboratory_hours,
        lecture_duration=payload.lecture_duration,
        laboratory_duration=payload.laboratory_duration,
        required_room_type=payload.required_room_type,
        required_lab_room_type=payload.required_lab_room_type,
        equipment_requirements=payload.equipment_requirements,
        is_demanding=payload.is_demanding,
    )
    db.add(subject)
    db.flush()
    if payload.qualified_faculty_ids:
        _sync_subject_faculty(db, subject.id, payload.qualified_faculty_ids)
    record_audit_log(db, "subject", subject.id, "create", f"Created subject {subject.code} - {subject.name}")
    db.commit()
    return get_subject(subject.id, db)


@router.put("/{subject_id}", response_model=SubjectRead)
def update_subject(
    subject_id: int, payload: SubjectUpdate, db: Session = Depends(get_db)
) -> SubjectRead:
    subject = db.get(Subject, subject_id)
    if not subject:
        raise NotFoundError("Subject", subject_id)

    data = payload.model_dump(exclude_unset=True)
    qual_ids = data.pop("qualified_faculty_ids", None)

    if "department_id" in data and not db.get(Department, data["department_id"]):
        raise NotFoundError("Department", data["department_id"])
    if "semester_id" in data and data["semester_id"] is not None:
        sem = db.get(Semester, data["semester_id"])
        if not sem:
            raise NotFoundError("Semester", data["semester_id"])
        data["semester_number"] = sem.semester_number
    elif "semester_number" in data and data["semester_number"] is not None:
        config = get_or_create_active_config(db)
        matched_sem = (
            db.query(Semester)
            .filter(
                Semester.semester_number == data["semester_number"],
                *(
                    [Semester.academic_year_id == config.academic_year_id]
                    if config.academic_year_id
                    else []
                ),
            )
            .order_by(Semester.id.asc())
            .first()
        )
        if matched_sem:
            data["semester_id"] = matched_sem.id

    if "code" in data and data["code"]:
        data["code"] = data["code"].strip().upper()
        dup = db.query(Subject).filter(Subject.code == data["code"], Subject.id != subject_id).first()
        if dup:
            raise ConflictError(f"Subject code '{data['code']}' already exists.")

    for k, v in data.items():
        setattr(subject, k, v)

    if qual_ids is not None:
        _sync_subject_faculty(db, subject.id, qual_ids)

    record_audit_log(db, "subject", subject.id, "update", f"Updated subject {subject.code}")
    db.commit()
    return get_subject(subject_id, db)


@router.delete("/{subject_id}", response_model=DeleteResponse)
def delete_subject(subject_id: int, db: Session = Depends(get_db)) -> DeleteResponse:
    subject = db.get(Subject, subject_id)
    if not subject:
        raise NotFoundError("Subject", subject_id)
    session_count = db.query(TimetableSession).filter(TimetableSession.subject_id == subject_id).count()
    if session_count:
        raise ConflictError(
            f"Cannot delete subject '{subject.code}' because it has {session_count} scheduled timetable session(s)."
        )
    code = subject.code
    db.delete(subject)
    record_audit_log(db, "subject", subject_id, "delete", f"Deleted subject {code}")
    db.commit()
    return DeleteResponse(deleted=True, id=subject_id, message=f"Subject '{code}' deleted.")

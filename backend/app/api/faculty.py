from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.auth import require_admin
from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import hash_password
from app.database.session import get_db
from app.models import (
    AuditLog,
    Department,
    Faculty,
    FacultyAvailability,
    FacultyRequest,
    FacultySubjectQualification,
    Subject,
    TimetableSession,
    UnavailabilityReport,
    User,
)
from app.schemas.academic import (
    AvailabilityWindowSchema,
    FacultyCreate,
    FacultyRead,
    FacultyUpdate,
    QualifiedSubjectSummary,
)
from app.schemas.auth import FacultyAccountProvisionRequest, FacultyAccountStatusRead
from app.schemas.common import DeleteResponse
from app.services.audit_service import record_audit_log
from app.utils.time_utils import normalize_day_name

router = APIRouter(
    prefix="/api/faculty",
    tags=["Faculty"],
    dependencies=[Depends(require_admin)],
)


def _inspect_faculty_dependencies(
    db: Session, fac: Faculty
) -> Tuple[bool, Optional[str]]:
    """
    Determine whether a faculty record can be permanently deleted without losing
    timetable sessions, requests, unavailability/conflict reports, or operational history.
    """
    reasons: List[str] = []

    session_count = (
        db.query(TimetableSession.id).filter(TimetableSession.faculty_id == fac.id).count()
    )
    if session_count:
        reasons.append(f"{session_count} scheduled timetable session(s)")

    request_count = (
        db.query(FacultyRequest.id).filter(FacultyRequest.faculty_id == fac.id).count()
    )
    if request_count:
        reasons.append(f"{request_count} faculty request(s)")

    unavail_count = (
        db.query(UnavailabilityReport.id)
        .filter(UnavailabilityReport.faculty_id == fac.id)
        .count()
    )
    if unavail_count:
        reasons.append(f"{unavail_count} unavailability report(s)")

    has_login_history = bool(fac.user_account and fac.user_account.last_login_at is not None)
    if not has_login_history:
        has_login_history = (
            db.query(AuditLog.id)
            .filter(AuditLog.entity_type == "auth", AuditLog.actor == fac.email)
            .first()
            is not None
        )
    if has_login_history:
        reasons.append("portal login history")

    ops_audit_count = (
        db.query(AuditLog.id)
        .filter(
            or_(
                AuditLog.actor == fac.email,
                (
                    (AuditLog.entity_type == "faculty")
                    & (AuditLog.entity_id == str(fac.id))
                    & (AuditLog.action.in_(("deactivate", "reactivate")))
                ),
            )
        )
        .count()
    )
    if ops_audit_count and not has_login_history:
        reasons.append("institutional audit history")

    if reasons:
        detail = ", ".join(reasons)
        return (
            False,
            f"Cannot permanently delete faculty '{fac.name}' because dependent/historical records exist ({detail}). Deactivate this faculty member instead to preserve institutional history.",
        )
    return True, None


def _to_faculty_read(fac: Faculty, db: Optional[Session] = None) -> FacultyRead:
    qual_subjects = [
        QualifiedSubjectSummary(id=q.subject.id, code=q.subject.code, name=q.subject.name)
        for q in fac.qualifications
        if q.subject is not None
    ]
    avail_windows = [
        AvailabilityWindowSchema(
            day_of_week=w.day_of_week,
            start_time=w.start_time,
            end_time=w.end_time,
            is_available=w.is_available,
            preference_weight=w.preference_weight,
        )
        for w in fac.availability_windows
    ]
    can_delete = True
    delete_block_reason: Optional[str] = None
    if db is not None:
        can_delete, delete_block_reason = _inspect_faculty_dependencies(db, fac)

    return FacultyRead(
        id=fac.id,
        name=fac.name,
        email=fac.email,
        department_id=fac.department_id,
        designation=fac.designation,
        max_weekly_workload=fac.max_weekly_workload,
        unavailable_days=fac.unavailable_days or [],
        unavailable_time_slots=fac.unavailable_time_slots or [],
        preferred_time_window=fac.preferred_time_window,
        status=fac.status,
        department_name=fac.department.name if fac.department else None,
        qualified_subject_ids=[s.id for s in qual_subjects],
        qualified_subjects=qual_subjects,
        availability_windows=avail_windows,
        has_account=fac.user_account is not None,
        can_delete=can_delete,
        delete_block_reason=delete_block_reason,
        created_at=fac.created_at,
        updated_at=fac.updated_at,
    )


def _sync_faculty_subjects(db: Session, faculty_id: int, subject_ids: List[int]) -> None:
    db.query(FacultySubjectQualification).filter(
        FacultySubjectQualification.faculty_id == faculty_id
    ).delete()
    for sid in sorted(set(subject_ids)):
        if not db.get(Subject, sid):
            raise NotFoundError("Subject", sid)
        db.add(FacultySubjectQualification(faculty_id=faculty_id, subject_id=sid))


def _sync_faculty_availability(
    db: Session, faculty_id: int, windows: List[AvailabilityWindowSchema]
) -> None:
    db.query(FacultyAvailability).filter(FacultyAvailability.faculty_id == faculty_id).delete()
    for w in windows:
        db.add(
            FacultyAvailability(
                faculty_id=faculty_id,
                day_of_week=normalize_day_name(w.day_of_week),
                start_time=w.start_time,
                end_time=w.end_time,
                is_available=w.is_available,
                preference_weight=w.preference_weight,
            )
        )


@router.get("", response_model=List[FacultyRead])
def list_faculty(
    department_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[FacultyRead]:
    query = db.query(Faculty).options(
        joinedload(Faculty.department),
        joinedload(Faculty.qualifications).joinedload(FacultySubjectQualification.subject),
        joinedload(Faculty.availability_windows),
        joinedload(Faculty.user_account),
    )
    if department_id is not None:
        query = query.filter(Faculty.department_id == department_id)
    if status_filter:
        query = query.filter(Faculty.status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Faculty.name.ilike(pattern),
                Faculty.email.ilike(pattern),
                Faculty.designation.ilike(pattern),
            )
        )
    rows = query.order_by(Faculty.name.asc()).all()
    return [_to_faculty_read(f, db) for f in rows]


@router.get("/{faculty_id}", response_model=FacultyRead)
def get_faculty(faculty_id: int, db: Session = Depends(get_db)) -> FacultyRead:
    fac = (
        db.query(Faculty)
        .options(
            joinedload(Faculty.department),
            joinedload(Faculty.qualifications).joinedload(FacultySubjectQualification.subject),
            joinedload(Faculty.availability_windows),
            joinedload(Faculty.user_account),
        )
        .filter(Faculty.id == faculty_id)
        .first()
    )
    if not fac:
        raise NotFoundError("Faculty", faculty_id)
    return _to_faculty_read(fac, db)


@router.post("", response_model=FacultyRead, status_code=status.HTTP_201_CREATED)
def create_faculty(payload: FacultyCreate, db: Session = Depends(get_db)) -> FacultyRead:
    if not db.get(Department, payload.department_id):
        raise NotFoundError("Department", payload.department_id)
    email = payload.email.strip().lower()
    if db.query(Faculty).filter(Faculty.email == email).first():
        raise ConflictError(f"Faculty with email '{email}' already exists.")

    fac = Faculty(
        name=payload.name.strip(),
        email=email,
        department_id=payload.department_id,
        designation=payload.designation.strip(),
        max_weekly_workload=payload.max_weekly_workload,
        unavailable_days=[normalize_day_name(d) for d in payload.unavailable_days],
        unavailable_time_slots=payload.unavailable_time_slots,
        preferred_time_window=payload.preferred_time_window,
        status=payload.status,
    )
    db.add(fac)
    db.flush()

    if payload.qualified_subject_ids:
        _sync_faculty_subjects(db, fac.id, payload.qualified_subject_ids)
    if payload.availability_windows:
        _sync_faculty_availability(db, fac.id, payload.availability_windows)
    if payload.account_password:
        existing_user = db.query(User).filter(User.email == email).first()
        if existing_user:
            raise ConflictError(f"A user account with email '{email}' already exists.")
        db.add(
            User(
                email=email,
                full_name=fac.name,
                password_hash=hash_password(payload.account_password),
                role="faculty",
                faculty_id=fac.id,
                is_active=fac.status == "active",
            )
        )

    record_audit_log(db, "faculty", fac.id, "create", f"Created faculty {fac.name}")
    db.commit()
    return get_faculty(fac.id, db)


@router.put("/{faculty_id}", response_model=FacultyRead)
def update_faculty(
    faculty_id: int, payload: FacultyUpdate, db: Session = Depends(get_db)
) -> FacultyRead:
    fac = db.get(Faculty, faculty_id)
    if not fac:
        raise NotFoundError("Faculty", faculty_id)

    data = payload.model_dump(exclude_unset=True)
    qual_ids = data.pop("qualified_subject_ids", None)
    avail_windows = data.pop("availability_windows", None)

    if "department_id" in data and not db.get(Department, data["department_id"]):
        raise NotFoundError("Department", data["department_id"])

    if "email" in data and data["email"]:
        data["email"] = data["email"].strip().lower()
        dup = db.query(Faculty).filter(Faculty.email == data["email"], Faculty.id != faculty_id).first()
        if dup:
            raise ConflictError(f"Email '{data['email']}' is already in use.")

    if "unavailable_days" in data and data["unavailable_days"] is not None:
        data["unavailable_days"] = [normalize_day_name(d) for d in data["unavailable_days"]]

    for k, v in data.items():
        setattr(fac, k, v)

    if qual_ids is not None:
        _sync_faculty_subjects(db, fac.id, qual_ids)
    if avail_windows is not None:
        parsed_windows = [AvailabilityWindowSchema(**w) if isinstance(w, dict) else w for w in avail_windows]
        _sync_faculty_availability(db, fac.id, parsed_windows)

    record_audit_log(db, "faculty", fac.id, "update", f"Updated faculty {fac.name}")
    if fac.user_account is not None:
        fac.user_account.email = fac.email
        fac.user_account.full_name = fac.name
    db.commit()
    return get_faculty(faculty_id, db)


@router.get("/{faculty_id}/account", response_model=FacultyAccountStatusRead)
def get_faculty_account_status(
    faculty_id: int, db: Session = Depends(get_db)
) -> FacultyAccountStatusRead:
    fac = db.get(Faculty, faculty_id)
    if not fac:
        raise NotFoundError("Faculty", faculty_id)
    user = fac.user_account
    return FacultyAccountStatusRead(
        faculty_id=fac.id,
        has_account=user is not None,
        email=user.email if user else fac.email,
        is_active=user.is_active if user else None,
        last_login_at=user.last_login_at if user else None,
    )


@router.post("/{faculty_id}/account", response_model=FacultyAccountStatusRead)
def provision_faculty_account(
    faculty_id: int,
    payload: FacultyAccountProvisionRequest,
    db: Session = Depends(get_db),
) -> FacultyAccountStatusRead:
    """Create or update login credentials for an existing faculty member."""
    fac = db.get(Faculty, faculty_id)
    if not fac:
        raise NotFoundError("Faculty", faculty_id)

    norm_email = fac.email.strip().lower()
    user = db.query(User).filter(User.faculty_id == fac.id).first()
    if user:
        user.email = norm_email
        user.full_name = fac.name
        user.password_hash = hash_password(payload.password)
        user.is_active = payload.is_active
        action = "updated"
    else:
        dup_email = db.query(User).filter(User.email == norm_email).first()
        if dup_email:
            raise ConflictError(f"Email '{fac.email}' is already registered to another user account.")
        user = User(
            email=norm_email,
            full_name=fac.name,
            password_hash=hash_password(payload.password),
            role="faculty",
            faculty_id=fac.id,
            is_active=payload.is_active,
        )
        db.add(user)
        action = "created"

    record_audit_log(
        db,
        "faculty_account",
        fac.id,
        action,
        f"Faculty login account {action} for {fac.name} ({fac.email})",
    )
    db.commit()
    db.refresh(user)
    return FacultyAccountStatusRead(
        faculty_id=fac.id,
        has_account=True,
        email=user.email,
        is_active=user.is_active,
        last_login_at=user.last_login_at,
    )


@router.post("/{faculty_id}/deactivate", response_model=FacultyRead)
def deactivate_faculty(
    faculty_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> FacultyRead:
    """Deactivate a faculty member while preserving all historical sessions, requests, audit logs, and login credentials."""
    fac = db.get(Faculty, faculty_id)
    if not fac:
        raise NotFoundError("Faculty", faculty_id)
    fac.status = "inactive"
    record_audit_log(
        db,
        entity_type="faculty",
        entity_id=fac.id,
        action="deactivate",
        actor=current_user.email,
        summary=f"Deactivated faculty {fac.name} ({fac.email})",
        details={"faculty_id": fac.id, "email": fac.email, "previous_status": "active"},
    )
    db.commit()
    return get_faculty(faculty_id, db)


@router.post("/{faculty_id}/reactivate", response_model=FacultyRead)
def reactivate_faculty(
    faculty_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> FacultyRead:
    """Reactivate an inactive faculty member and restore login eligibility without altering history or credentials."""
    fac = db.get(Faculty, faculty_id)
    if not fac:
        raise NotFoundError("Faculty", faculty_id)
    fac.status = "active"
    record_audit_log(
        db,
        entity_type="faculty",
        entity_id=fac.id,
        action="reactivate",
        actor=current_user.email,
        summary=f"Reactivated faculty {fac.name} ({fac.email})",
        details={"faculty_id": fac.id, "email": fac.email},
    )
    db.commit()
    return get_faculty(faculty_id, db)


@router.delete("/{faculty_id}", response_model=DeleteResponse)
def delete_faculty(
    faculty_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DeleteResponse:
    fac = (
        db.query(Faculty)
        .options(joinedload(Faculty.user_account))
        .filter(Faculty.id == faculty_id)
        .first()
    )
    if not fac:
        raise NotFoundError("Faculty", faculty_id)

    can_delete, block_reason = _inspect_faculty_dependencies(db, fac)
    if not can_delete:
        raise ConflictError(block_reason or "Faculty has dependent records. Deactivate instead.")

    name = fac.name
    email = fac.email
    if fac.user_account is not None:
        # Remove unused linked user account cleanly so no orphan login remains
        db.delete(fac.user_account)
        db.flush()

    db.delete(fac)
    record_audit_log(
        db,
        entity_type="faculty",
        entity_id=faculty_id,
        action="delete",
        actor=current_user.email,
        summary=f"Permanently deleted unused faculty {name} ({email})",
    )
    db.commit()
    return DeleteResponse(deleted=True, id=faculty_id, message=f"Faculty '{name}' deleted.")

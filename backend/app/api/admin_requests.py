from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.api.faculty_portal import serialize_faculty_request
from app.core.auth import require_admin
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.database.session import get_db
from app.models import Faculty, FacultyRequest, Room, Timetable, TimetableSession, User
from app.schemas.portal import (
    AdminFacultyRequestDecision,
    FacultyRequestDetailResponse,
    FacultyRequestRead,
)
from app.schemas.scheduling import SessionAlternative, TimetableSessionUpdate
from app.services.audit_service import record_audit_log
from app.services.scheduling_service import serialize_session
from app.services.timetable_edit_service import (
    find_valid_alternatives_for_session,
    update_session_with_validation,
)
from app.utils.time_utils import normalize_day_name

router = APIRouter(
    prefix="/api/admin/faculty-requests",
    tags=["Admin Faculty Requests"],
    dependencies=[Depends(require_admin)],
)


def _load_request_or_404(db: Session, request_id: int) -> FacultyRequest:
    req = (
        db.query(FacultyRequest)
        .options(
            joinedload(FacultyRequest.faculty).joinedload(Faculty.department),
            joinedload(FacultyRequest.timetable),
            joinedload(FacultyRequest.preferred_room),
        )
        .filter(FacultyRequest.id == request_id)
        .first()
    )
    if not req:
        raise NotFoundError("FacultyRequest", request_id)
    return req


@router.get("", response_model=List[FacultyRequestRead])
def list_admin_faculty_requests(
    status_filter: Optional[str] = Query(
        default=None, alias="status", pattern="^(pending|approved|rejected|resolved)$"
    ),
    db: Session = Depends(get_db),
) -> List[FacultyRequestRead]:
    """List faculty requests for administrator review, optionally filtered by status."""
    query = db.query(FacultyRequest).options(
        joinedload(FacultyRequest.faculty).joinedload(Faculty.department),
        joinedload(FacultyRequest.timetable),
        joinedload(FacultyRequest.preferred_room),
    )
    if status_filter:
        query = query.filter(FacultyRequest.status == status_filter)
    rows = query.order_by(FacultyRequest.created_at.desc(), FacultyRequest.id.desc()).all()
    return [serialize_faculty_request(r) for r in rows]


@router.get("/{request_id}", response_model=FacultyRequestDetailResponse)
def get_admin_faculty_request_detail(
    request_id: int,
    db: Session = Depends(get_db),
) -> FacultyRequestDetailResponse:
    """Inspect a faculty request with live session details and feasible conflict-free alternatives."""
    req = _load_request_or_404(db, request_id)
    notes: List[str] = []
    current_session_read = None
    alternatives: List[SessionAlternative] = []

    if req.session_id is not None:
        session = (
            db.query(TimetableSession)
            .options(
                joinedload(TimetableSession.batch).joinedload(
                    __import__("app.models", fromlist=["Batch"]).Batch.department
                ),
                joinedload(TimetableSession.subject),
                joinedload(TimetableSession.faculty),
                joinedload(TimetableSession.room),
            )
            .filter(TimetableSession.id == req.session_id)
            .first()
        )
        if not session:
            notes.append("The originally referenced timetable session no longer exists.")
        else:
            current_session_read = serialize_session(session)
            raw_alts = find_valid_alternatives_for_session(db, session, limit=20)
            for alt in raw_alts:
                # For leave/unavailability, exclude keeping the unavailable faculty on their requested unavailable day
                if (
                    req.request_type == "leave_unavailability"
                    and req.day_of_week
                    and alt["day_of_week"] == req.day_of_week
                    and alt["faculty_id"] == req.faculty_id
                ):
                    continue
                # Skip identical slot/room/faculty
                if (
                    alt["day_of_week"] == session.day_of_week
                    and alt["start_time"] == session.start_time
                    and alt["room_id"] == session.room_id
                    and alt["faculty_id"] == session.faculty_id
                ):
                    continue
                alternatives.append(SessionAlternative(**alt))

            if req.preferred_day or req.preferred_start_time or req.preferred_room_id:
                pref_day = normalize_day_name(req.preferred_day) if req.preferred_day else None
                pref_match = any(
                    (pref_day is None or a.day_of_week == pref_day)
                    and (req.preferred_start_time is None or a.start_time == req.preferred_start_time)
                    and (req.preferred_room_id is None or a.room_id == req.preferred_room_id)
                    for a in alternatives
                )
                if pref_match:
                    notes.append("Faculty's preferred alternative is feasible with zero hard-constraint conflicts.")
                else:
                    notes.append(
                        "Faculty's preferred alternative creates a hard-constraint conflict or unavailability; review feasible alternatives below."
                    )

            if not alternatives:
                notes.append(
                    "No feasible conflict-free alternative slots, rooms, or qualified replacement faculty are available under current hard constraints."
                )
            else:
                notes.append(f"Found {len(alternatives)} conflict-free alternative(s) verified against all hard constraints.")
    else:
        # Unavailability request without a specific session: check if sessions exist on that day
        if req.day_of_week:
            tt = (
                db.query(Timetable)
                .filter(Timetable.status == "published")
                .order_by(Timetable.published_at.desc(), Timetable.id.desc())
                .first()
            )
            if tt:
                day_sessions = (
                    db.query(TimetableSession)
                    .filter(
                        TimetableSession.timetable_id == tt.id,
                        TimetableSession.faculty_id == req.faculty_id,
                        TimetableSession.day_of_week == req.day_of_week,
                        TimetableSession.status != "cancelled",
                    )
                    .all()
                )
                if day_sessions:
                    notes.append(
                        f"Faculty has {len(day_sessions)} scheduled session(s) on {req.day_of_week} in published timetable '{tt.name}'. Use Conflict Assistant to reschedule multiple sessions if needed, or mark as Resolved."
                    )
                else:
                    notes.append(
                        f"No scheduled classes fall on {req.day_of_week} in the active published timetable. Safe to approve or resolve."
                    )

    return FacultyRequestDetailResponse(
        request=serialize_faculty_request(req),
        current_session=current_session_read,
        feasible_alternatives=alternatives[:12],
        evaluation_notes=notes,
    )


@router.post("/{request_id}/decide", response_model=FacultyRequestRead)
def decide_faculty_request(
    request_id: int,
    payload: AdminFacultyRequestDecision,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> FacultyRequestRead:
    """
    Atomically approve, resolve, or reject a faculty request.
    Approving a session change validates all hard constraints before committing.
    """
    req = _load_request_or_404(db, request_id)
    if req.status != "pending":
        raise ConflictError(
            f"Faculty request #{request_id} has already been processed (status='{req.status}')."
        )

    now = datetime.now(timezone.utc)
    remarks = payload.admin_remarks.strip() if payload.admin_remarks else None

    if payload.decision == "reject":
        if not remarks:
            raise ValidationDomainError("Administrator remarks are required when rejecting a request.")
        updated_count = (
            db.query(FacultyRequest)
            .filter(FacultyRequest.id == request_id, FacultyRequest.status == "pending")
            .update(
                {
                    FacultyRequest.status: "rejected",
                    FacultyRequest.admin_remarks: remarks,
                    FacultyRequest.decided_by_user_id: current_admin.id,
                    FacultyRequest.decided_at: now,
                },
                synchronize_session=False,
            )
        )
        if updated_count != 1:
            db.rollback()
            raise ConflictError("Request was concurrently modified by another administrator.")

        record_audit_log(
            db,
            entity_type="faculty_request",
            entity_id=request_id,
            action="reject",
            actor=current_admin.email,
            summary=f"Rejected faculty request #{request_id}: {remarks}",
        )
        db.commit()
        return serialize_faculty_request(_load_request_or_404(db, request_id))

    # Approve or Resolve
    applied_changes: dict = {}
    has_target_override = any(
        v is not None
        for v in (
            payload.target_day,
            payload.target_start_time,
            payload.target_room_id,
            payload.target_faculty_id,
        )
    )

    if payload.decision == "approve" and req.session_id is not None:
        session = db.get(TimetableSession, req.session_id)
        if not session:
            raise NotFoundError("TimetableSession", req.session_id)

        target_day = normalize_day_name(payload.target_day) if payload.target_day else session.day_of_week
        target_start = payload.target_start_time or session.start_time
        target_room_id = payload.target_room_id if payload.target_room_id is not None else session.room_id
        target_faculty_id = (
            payload.target_faculty_id if payload.target_faculty_id is not None else session.faculty_id
        )

        # Ensure approving a session-level request actually changes something valid
        if (
            not has_target_override
            or (
                target_day == session.day_of_week
                and target_start == session.start_time
                and target_room_id == session.room_id
                and target_faculty_id == session.faculty_id
            )
        ):
            raise ValidationDomainError(
                "Select a valid alternative slot, room, or replacement faculty before approving this session request."
            )

        if (
            req.request_type == "leave_unavailability"
            and req.day_of_week
            and target_day == req.day_of_week
            and target_faculty_id == req.faculty_id
        ):
            raise ValidationDomainError(
                f"Cannot keep unavailable faculty assigned on {req.day_of_week}. Choose a replacement faculty or another day."
            )

        # Validate & apply within the same transaction before marking request approved
        edit_result = update_session_with_validation(
            db,
            session.id,
            TimetableSessionUpdate(
                day_of_week=target_day,
                start_time=target_start,
                room_id=target_room_id,
                faculty_id=target_faculty_id,
                notes=f"Updated via Faculty Request #{req.id}",
            ),
            commit=False,
            actor=current_admin.email,
        )
        applied_changes = {
            "session_id": session.id,
            "day_of_week": target_day,
            "start_time": edit_result["session"].start_time,
            "end_time": edit_result["session"].end_time,
            "room_id": target_room_id,
            "room_name": edit_result["session"].room_name,
            "faculty_id": target_faculty_id,
            "faculty_name": edit_result["session"].faculty_name,
        }

    new_status = "approved" if payload.decision == "approve" else "resolved"
    updated_count = (
        db.query(FacultyRequest)
        .filter(FacultyRequest.id == request_id, FacultyRequest.status == "pending")
        .update(
            {
                FacultyRequest.status: new_status,
                FacultyRequest.admin_remarks: remarks or f"Request {new_status} by administrator.",
                FacultyRequest.decided_by_user_id: current_admin.id,
                FacultyRequest.decided_at: now,
                FacultyRequest.applied_changes: applied_changes,
            },
            synchronize_session=False,
        )
    )
    if updated_count != 1:
        db.rollback()
        raise ConflictError("Request was concurrently modified by another administrator.")

    record_audit_log(
        db,
        entity_type="faculty_request",
        entity_id=request_id,
        action=new_status,
        actor=current_admin.email,
        summary=f"{new_status.capitalize()} faculty request #{request_id} for {req.faculty.name if req.faculty else req.faculty_id}",
        details=applied_changes,
    )
    db.commit()
    return serialize_faculty_request(_load_request_or_404(db, request_id))

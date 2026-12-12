from datetime import datetime, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session, joinedload

from app.core.auth import require_faculty
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationDomainError
from app.database.session import get_db
from app.models import (
    Batch,
    Faculty,
    FacultyRequest,
    Room,
    Timetable,
    TimetableSession,
    User,
)
from app.scheduling.slot_builder import build_time_slots
from app.schemas.portal import (
    FacultyDashboardResponse,
    FacultyProfileBrief,
    FacultyRequestCreate,
    FacultyRequestRead,
    FacultyRequestSummary,
    FacultyRoomOption,
)
from app.services.audit_service import get_or_create_active_config, record_audit_log
from app.services.scheduling_service import serialize_session
from app.utils.time_utils import normalize_day_name

router = APIRouter(prefix="/api/faculty-portal", tags=["Faculty Portal"])


def _get_latest_published_timetable(db: Session) -> Optional[Timetable]:
    return (
        db.query(Timetable)
        .filter(Timetable.status == "published")
        .order_by(Timetable.published_at.desc(), Timetable.id.desc())
        .first()
    )


def serialize_faculty_request(req: FacultyRequest) -> FacultyRequestRead:
    return FacultyRequestRead(
        id=req.id,
        faculty_id=req.faculty_id,
        faculty_name=req.faculty.name if req.faculty else str(req.faculty_id),
        faculty_email=req.faculty.email if req.faculty else "",
        department_name=(
            req.faculty.department.name
            if req.faculty and req.faculty.department
            else None
        ),
        request_type=req.request_type,
        requested_date=req.requested_date,
        day_of_week=req.day_of_week,
        timetable_id=req.timetable_id,
        timetable_name=req.timetable.name if req.timetable else None,
        timetable_status=req.timetable.status if req.timetable else None,
        session_id=req.session_id,
        session_snapshot=req.session_snapshot or {},
        requested_change=req.requested_change,
        reason=req.reason,
        preferred_day=req.preferred_day,
        preferred_start_time=req.preferred_start_time,
        preferred_room_id=req.preferred_room_id,
        preferred_room_name=req.preferred_room.name if req.preferred_room else None,
        preferred_alternative=req.preferred_alternative,
        faculty_remarks=req.faculty_remarks,
        status=req.status,
        admin_remarks=req.admin_remarks,
        decided_at=req.decided_at,
        applied_changes=req.applied_changes or {},
        created_at=req.created_at,
        updated_at=req.updated_at,
    )


@router.get("/dashboard", response_model=FacultyDashboardResponse)
def get_faculty_dashboard(
    current_user: User = Depends(require_faculty),
    db: Session = Depends(get_db),
) -> FacultyDashboardResponse:
    """Return authenticated faculty member's timetable, summaries, and request counts."""
    fac = (
        db.query(Faculty)
        .options(joinedload(Faculty.department))
        .filter(Faculty.id == current_user.faculty_id)
        .first()
    )
    if not fac:
        raise NotFoundError("Faculty", current_user.faculty_id)

    config = get_or_create_active_config(db)
    slots, working_days = build_time_slots(config)
    slot_dicts = [
        {
            "slot_id": s.slot_id,
            "day_of_week": s.day_of_week,
            "slot_index": s.slot_index,
            "start_time": s.start_time,
            "end_time": s.end_time,
            "period_block": s.period_block,
        }
        for s in slots
    ]

    try:
        tz = ZoneInfo(config.timezone or "Asia/Kolkata")
    except Exception:
        tz = timezone.utc  # type: ignore[assignment]
    now_local = datetime.now(tz)
    today_day = now_local.strftime("%A")
    now_hhmm = now_local.strftime("%H:%M")

    tt = _get_latest_published_timetable(db)
    sessions: List[TimetableSession] = []
    if tt:
        sessions = (
            db.query(TimetableSession)
            .options(
                joinedload(TimetableSession.batch).joinedload(Batch.department),
                joinedload(TimetableSession.subject),
                joinedload(TimetableSession.faculty),
                joinedload(TimetableSession.room),
            )
            .filter(
                TimetableSession.timetable_id == tt.id,
                TimetableSession.faculty_id == fac.id,
                TimetableSession.status != "cancelled",
            )
            .order_by(TimetableSession.day_of_week.asc(), TimetableSession.start_time.asc())
            .all()
        )

    day_rank = {d: idx for idx, d in enumerate(working_days)}
    serialized = sorted(
        [serialize_session(s) for s in sessions],
        key=lambda s: (day_rank.get(s.day_of_week, 99), s.start_time),
    )

    todays_classes = [s for s in serialized if s.day_of_week == today_day]
    today_idx = day_rank.get(today_day, -1)
    upcoming_classes = [
        s
        for s in serialized
        if (s.day_of_week == today_day and s.start_time >= now_hhmm)
        or (today_idx >= 0 and day_rank.get(s.day_of_week, -1) > today_idx)
        or (today_idx < 0)
    ][:8]

    weekly_hours = round(sum(s.duration_minutes for s in sessions) / 60.0, 1)

    reqs = (
        db.query(FacultyRequest)
        .filter(FacultyRequest.faculty_id == fac.id)
        .all()
    )
    summary = FacultyRequestSummary(
        total=len(reqs),
        pending=sum(1 for r in reqs if r.status == "pending"),
        approved=sum(1 for r in reqs if r.status == "approved"),
        rejected=sum(1 for r in reqs if r.status == "rejected"),
        resolved=sum(1 for r in reqs if r.status == "resolved"),
    )

    return FacultyDashboardResponse(
        faculty=FacultyProfileBrief(
            id=fac.id,
            name=fac.name,
            email=fac.email,
            designation=fac.designation,
            department_name=fac.department.name if fac.department else None,
            max_weekly_workload=fac.max_weekly_workload,
            status=fac.status,
        ),
        timetable_id=tt.id if tt else None,
        timetable_name=tt.name if tt else None,
        timetable_status=tt.status if tt else None,
        timetable_version=tt.version if tt else None,
        working_days=working_days,
        time_slots=slot_dicts,
        today_day=today_day,
        todays_classes=todays_classes,
        upcoming_classes=upcoming_classes,
        weekly_sessions=serialized,
        weekly_teaching_hours=weekly_hours,
        request_summary=summary,
    )


@router.get("/rooms", response_model=List[FacultyRoomOption])
def list_active_rooms_for_faculty(
    current_user: User = Depends(require_faculty),
    db: Session = Depends(get_db),
) -> List[FacultyRoomOption]:
    """Read-only list of active rooms for preferred alternative selection."""
    rooms = (
        db.query(Room)
        .filter(Room.operational_status == "active")
        .order_by(Room.building.asc(), Room.name.asc())
        .all()
    )
    return [
        FacultyRoomOption(
            id=r.id,
            name=r.name,
            building=r.building,
            room_type=r.room_type,
            capacity=r.capacity,
        )
        for r in rooms
    ]


@router.get("/requests", response_model=List[FacultyRequestRead])
def list_my_requests(
    current_user: User = Depends(require_faculty),
    db: Session = Depends(get_db),
) -> List[FacultyRequestRead]:
    """List requests belonging strictly to the authenticated faculty member."""
    rows = (
        db.query(FacultyRequest)
        .options(
            joinedload(FacultyRequest.faculty).joinedload(Faculty.department),
            joinedload(FacultyRequest.timetable),
            joinedload(FacultyRequest.preferred_room),
        )
        .filter(FacultyRequest.faculty_id == current_user.faculty_id)
        .order_by(FacultyRequest.created_at.desc(), FacultyRequest.id.desc())
        .all()
    )
    return [serialize_faculty_request(r) for r in rows]


@router.post("/requests", response_model=FacultyRequestRead, status_code=status.HTTP_201_CREATED)
def submit_faculty_request(
    payload: FacultyRequestCreate,
    current_user: User = Depends(require_faculty),
    db: Session = Depends(get_db),
) -> FacultyRequestRead:
    """Submit a leave/unavailability or timetable change request without modifying timetables."""
    faculty_id = current_user.faculty_id
    assert faculty_id is not None

    session_obj: Optional[TimetableSession] = None
    timetable_id: Optional[int] = None
    session_snapshot: dict = {}

    if payload.session_id is not None:
        session_obj = (
            db.query(TimetableSession)
            .options(
                joinedload(TimetableSession.batch),
                joinedload(TimetableSession.subject),
                joinedload(TimetableSession.faculty),
                joinedload(TimetableSession.room),
                joinedload(TimetableSession.timetable),
            )
            .filter(TimetableSession.id == payload.session_id)
            .first()
        )
        if not session_obj:
            raise NotFoundError("TimetableSession", payload.session_id)
        if session_obj.faculty_id != faculty_id:
            raise ForbiddenError(
                "You can only submit requests for timetable sessions assigned to you."
            )
        timetable_id = session_obj.timetable_id
        session_snapshot = {
            "session_id": session_obj.id,
            "timetable_id": session_obj.timetable_id,
            "batch_id": session_obj.batch_id,
            "batch_name": session_obj.batch.name if session_obj.batch else str(session_obj.batch_id),
            "subject_id": session_obj.subject_id,
            "subject_code": session_obj.subject.code if session_obj.subject else "",
            "subject_name": session_obj.subject.name if session_obj.subject else "",
            "faculty_id": session_obj.faculty_id,
            "faculty_name": session_obj.faculty.name if session_obj.faculty else "",
            "room_id": session_obj.room_id,
            "room_name": session_obj.room.name if session_obj.room else "",
            "day_of_week": session_obj.day_of_week,
            "start_time": session_obj.start_time,
            "end_time": session_obj.end_time,
            "session_type": session_obj.session_type,
            "duration_minutes": session_obj.duration_minutes,
        }
    elif payload.request_type == "timetable_change":
        raise ValidationDomainError(
            "An affected timetable session must be selected when requesting a timetable change."
        )

    day_of_week = normalize_day_name(payload.day_of_week) if payload.day_of_week else None
    if not day_of_week and payload.requested_date is not None:
        day_of_week = payload.requested_date.strftime("%A")
    elif not day_of_week and session_obj is not None:
        day_of_week = session_obj.day_of_week

    if payload.request_type == "leave_unavailability" and payload.requested_date is None and not day_of_week:
        raise ValidationDomainError("Please specify a date or day of week for unavailability.")

    if payload.preferred_room_id is not None and not db.get(Room, payload.preferred_room_id):
        raise NotFoundError("Room", payload.preferred_room_id)

    preferred_day = normalize_day_name(payload.preferred_day) if payload.preferred_day else None

    if timetable_id is None:
        latest_pub = _get_latest_published_timetable(db)
        timetable_id = latest_pub.id if latest_pub else None

    req = FacultyRequest(
        faculty_id=faculty_id,
        request_type=payload.request_type,
        requested_date=payload.requested_date,
        day_of_week=day_of_week,
        timetable_id=timetable_id,
        session_id=session_obj.id if session_obj else None,
        session_snapshot=session_snapshot,
        requested_change=payload.requested_change.strip() if payload.requested_change else None,
        reason=payload.reason.strip(),
        preferred_day=preferred_day,
        preferred_start_time=payload.preferred_start_time,
        preferred_room_id=payload.preferred_room_id,
        preferred_alternative=payload.preferred_alternative.strip() if payload.preferred_alternative else None,
        faculty_remarks=payload.faculty_remarks.strip() if payload.faculty_remarks else None,
        status="pending",
    )
    db.add(req)
    db.flush()

    record_audit_log(
        db,
        entity_type="faculty_request",
        entity_id=req.id,
        action="submit",
        actor=current_user.email,
        summary=f"Faculty request #{req.id} ({req.request_type}) submitted by {current_user.full_name}",
        details={"session_id": req.session_id, "requested_date": str(req.requested_date) if req.requested_date else None},
    )
    db.commit()

    refreshed = (
        db.query(FacultyRequest)
        .options(
            joinedload(FacultyRequest.faculty).joinedload(Faculty.department),
            joinedload(FacultyRequest.timetable),
            joinedload(FacultyRequest.preferred_room),
        )
        .filter(FacultyRequest.id == req.id)
        .first()
    )
    return serialize_faculty_request(refreshed or req)

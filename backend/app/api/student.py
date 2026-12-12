from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError
from app.database.session import get_db
from app.models import Batch, Department, Semester, Timetable, TimetableSession
from app.scheduling.slot_builder import build_time_slots
from app.schemas.portal import (
    StudentBatchOption,
    StudentDepartmentOption,
    StudentSelectionOptionsResponse,
    StudentSemesterOption,
    StudentSessionItem,
    StudentTimetableResponse,
)
from app.services.audit_service import get_or_create_active_config

router = APIRouter(prefix="/api/student", tags=["Student Portal (Public)"])


def _batch_to_option(b: Batch) -> StudentBatchOption:
    return StudentBatchOption(
        id=b.id,
        name=b.name,
        department_id=b.department_id,
        department_code=b.department.code if b.department else "",
        department_name=b.department.name if b.department else "",
        semester_id=b.semester_id,
        semester_number=b.semester.semester_number if b.semester else 1,
        semester_name=b.semester.name if b.semester else "",
        academic_year_name=b.academic_year.name if b.academic_year else None,
        section=b.section,
    )


def _find_latest_published_timetable_for_batch(db: Session, batch: Batch) -> Optional[Timetable]:
    """Return ONLY the latest published timetable applicable to the given batch."""
    published = (
        db.query(Timetable)
        .filter(Timetable.status == "published")
        .order_by(Timetable.published_at.desc(), Timetable.id.desc())
        .all()
    )
    if not published:
        return None

    # 1. Exact department + semester + academic year match
    for tt in published:
        if (
            tt.department_id == batch.department_id
            and (tt.semester_id is None or tt.semester_id == batch.semester_id)
            and (tt.academic_year_id is None or tt.academic_year_id == batch.academic_year_id)
        ):
            return tt

    # 2. Institution-wide (department_id is None) matching semester/year
    for tt in published:
        if (
            tt.department_id is None
            and (tt.semester_id is None or tt.semester_id == batch.semester_id)
            and (tt.academic_year_id is None or tt.academic_year_id == batch.academic_year_id)
        ):
            return tt

    # 3. Any published timetable that actually contains sessions for this batch
    for tt in published:
        has_sessions = (
            db.query(TimetableSession.id)
            .filter(
                TimetableSession.timetable_id == tt.id,
                TimetableSession.batch_id == batch.id,
                TimetableSession.status != "cancelled",
            )
            .first()
        )
        if has_sessions:
            return tt

    return None


@router.get("/options", response_model=StudentSelectionOptionsResponse)
def get_student_selection_options(
    department_id: Optional[int] = Query(default=None),
    semester_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> StudentSelectionOptionsResponse:
    """
    Dynamically load active departments, semesters, and batches from SQLite
    for public student timetable selection.
    """
    departments = (
        db.query(Department)
        .filter(Department.status == "active")
        .order_by(Department.code.asc(), Department.name.asc())
        .all()
    )

    batch_query = (
        db.query(Batch)
        .options(
            joinedload(Batch.department),
            joinedload(Batch.semester),
            joinedload(Batch.academic_year),
        )
        .filter(Batch.status == "active")
    )
    if department_id is not None:
        batch_query = batch_query.filter(Batch.department_id == department_id)

    dept_batches = batch_query.order_by(Batch.name.asc()).all()

    # Ensure active configuration and semesters exist, then return all active semesters (1-8)
    get_or_create_active_config(db)
    semesters = (
        db.query(Semester)
        .options(joinedload(Semester.academic_year))
        .filter(Semester.status == "active")
        .order_by(Semester.semester_number.asc(), Semester.id.asc())
        .all()
    )

    filtered_batches = (
        [b for b in dept_batches if b.semester_id == semester_id]
        if semester_id is not None
        else dept_batches
    )

    return StudentSelectionOptionsResponse(
        departments=[
            StudentDepartmentOption(id=d.id, code=d.code, name=d.name) for d in departments
        ],
        semesters=[
            StudentSemesterOption(
                id=s.id,
                name=s.name,
                semester_number=s.semester_number,
                academic_year_id=s.academic_year_id,
                academic_year_name=s.academic_year.name if s.academic_year else None,
            )
            for s in semesters
        ],
        batches=[_batch_to_option(b) for b in filtered_batches],
    )


@router.get("/timetable", response_model=StudentTimetableResponse)
def get_student_published_timetable(
    batch_id: int = Query(..., ge=1),
    db: Session = Depends(get_db),
) -> StudentTimetableResponse:
    """
    Retrieve ONLY the latest published timetable for the requested student batch.
    Never exposes draft, validated, or archived schedules or private faculty data.
    """
    batch = (
        db.query(Batch)
        .options(
            joinedload(Batch.department),
            joinedload(Batch.semester),
            joinedload(Batch.academic_year),
        )
        .filter(Batch.id == batch_id, Batch.status == "active")
        .first()
    )
    if not batch:
        raise NotFoundError("Batch", batch_id)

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

    tt = _find_latest_published_timetable_for_batch(db, batch)
    batch_opt = _batch_to_option(batch)

    if not tt:
        return StudentTimetableResponse(
            has_published_timetable=False,
            message="No published timetable is currently available for this batch. Please check back once administration publishes the schedule.",
            batch=batch_opt,
            working_days=working_days,
            time_slots=slot_dicts,
            sessions=[],
        )

    sessions = (
        db.query(TimetableSession)
        .options(
            joinedload(TimetableSession.subject),
            joinedload(TimetableSession.faculty),
            joinedload(TimetableSession.room),
        )
        .filter(
            TimetableSession.timetable_id == tt.id,
            TimetableSession.batch_id == batch.id,
            TimetableSession.status != "cancelled",
        )
        .order_by(TimetableSession.day_of_week.asc(), TimetableSession.start_time.asc())
        .all()
    )

    if not sessions:
        return StudentTimetableResponse(
            has_published_timetable=False,
            message="No classes are scheduled for this batch in the currently published timetable.",
            timetable_id=tt.id,
            timetable_name=tt.name,
            timetable_version=tt.version,
            published_at=tt.published_at,
            batch=batch_opt,
            working_days=working_days,
            time_slots=slot_dicts,
            sessions=[],
        )

    return StudentTimetableResponse(
        has_published_timetable=True,
        timetable_id=tt.id,
        timetable_name=tt.name,
        timetable_version=tt.version,
        published_at=tt.published_at,
        batch=batch_opt,
        working_days=working_days,
        time_slots=slot_dicts,
        sessions=[
            StudentSessionItem(
                id=s.id,
                day_of_week=s.day_of_week,
                start_time=s.start_time,
                end_time=s.end_time,
                duration_minutes=s.duration_minutes,
                session_type=s.session_type,
                subject_code=s.subject.code if s.subject else None,
                subject_name=s.subject.name if s.subject else None,
                faculty_name=s.faculty.name if s.faculty else None,
                room_name=s.room.name if s.room else None,
                room_building=s.room.building if s.room else None,
                room_type=s.room.room_type if s.room else None,
                slot_index=s.slot_index,
                slot_span=s.slot_span,
            )
            for s in sessions
        ],
    )

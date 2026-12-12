from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session, joinedload

from app.models import (
    Batch,
    Faculty,
    FacultySubjectQualification,
    InstitutionalConfiguration,
    Room,
    Subject,
)

LAB_ONLY_EQUIPMENT = {"pc workstations", "oscilloscopes", "testing rig", "cnc", "microscope"}


@dataclass
class SessionRequirement:
    """Atomic weekly teaching block required by a batch for a subject."""

    req_index: int
    batch: Batch
    subject: Subject
    session_type: str  # "lecture" or "laboratory"
    duration_minutes: int
    slot_span: int
    required_room_type: str
    required_equipment: List[str]


def get_subjects_for_batch(batch: Batch, subjects: List[Subject]) -> List[Subject]:
    """Match active subjects belonging to a batch's department and semester."""
    batch_sem_num = batch.semester.semester_number if batch.semester else None
    matched: List[Subject] = []
    for subj in subjects:
        if subj.department_id != batch.department_id:
            continue
        if subj.semester_id is not None:
            if subj.semester_id == batch.semester_id:
                matched.append(subj)
            elif (
                batch.semester is not None
                and subj.semester is not None
                and subj.semester.academic_year_id != batch.semester.academic_year_id
                and subj.semester_number == batch.semester.semester_number
            ):
                matched.append(subj)
        elif batch_sem_num is not None and subj.semester_number == batch_sem_num:
            matched.append(subj)
    return matched


def generate_session_requirements(
    db: Session,
    config: InstitutionalConfiguration,
    academic_year_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    department_id: Optional[int] = None,
) -> Tuple[List[SessionRequirement], List[Batch], List[Subject], List[Faculty], List[Room], List[str]]:
    """Load institutional data from SQLite and build deterministic session requirements."""
    diagnostics: List[str] = []

    batch_q = (
        db.query(Batch)
        .options(joinedload(Batch.semester), joinedload(Batch.department))
        .filter(Batch.status == "active")
    )
    if academic_year_id is not None:
        batch_q = batch_q.filter(Batch.academic_year_id == academic_year_id)
    if semester_id is not None:
        batch_q = batch_q.filter(Batch.semester_id == semester_id)
    if department_id is not None:
        batch_q = batch_q.filter(Batch.department_id == department_id)
    batches = batch_q.order_by(Batch.id.asc()).all()

    subj_q = db.query(Subject).options(
        joinedload(Subject.semester),
        joinedload(Subject.qualifications).joinedload(FacultySubjectQualification.faculty),
    )
    if department_id is not None:
        subj_q = subj_q.filter(Subject.department_id == department_id)
    subjects = subj_q.order_by(Subject.id.asc()).all()

    faculty_list = (
        db.query(Faculty)
        .options(
            joinedload(Faculty.qualifications),
            joinedload(Faculty.availability_windows),
        )
        .filter(Faculty.status == "active")
        .order_by(Faculty.id.asc())
        .all()
    )

    rooms = (
        db.query(Room)
        .options(joinedload(Room.availability_windows))
        .filter(Room.operational_status == "active")
        .order_by(Room.id.asc())
        .all()
    )

    if not batches:
        diagnostics.append("No active batches found matching the selected scope.")
    if not subjects:
        diagnostics.append("No subjects found matching the selected scope.")
    if not faculty_list:
        diagnostics.append("No active faculty members found.")
    if not rooms:
        diagnostics.append("No active rooms available for scheduling.")

    slot_dur = config.slot_duration_minutes
    requirements: List[SessionRequirement] = []
    req_idx = 0

    for batch in batches:
        batch_subjects = get_subjects_for_batch(batch, subjects)
        if not batch_subjects:
            diagnostics.append(
                f"Batch '{batch.name}' has no matching subjects for department/semester."
            )
            continue

        for subj in batch_subjects:
            all_equip = list(subj.equipment_requirements or [])
            lecture_equip = [e for e in all_equip if e.strip().lower() not in LAB_ONLY_EQUIPMENT]

            if subj.weekly_lecture_hours > 0:
                lec_span = max(1, round(subj.lecture_duration / slot_dur))
                session_hours = max(1, (subj.lecture_duration // 60) or 1)
                num_lec_sessions = max(1, math.ceil(subj.weekly_lecture_hours / session_hours))
                for _ in range(num_lec_sessions):
                    requirements.append(
                        SessionRequirement(
                            req_index=req_idx,
                            batch=batch,
                            subject=subj,
                            session_type="lecture",
                            duration_minutes=lec_span * slot_dur,
                            slot_span=lec_span,
                            required_room_type=subj.required_room_type or "Classroom",
                            required_equipment=lecture_equip,
                        )
                    )
                    req_idx += 1

            if subj.weekly_laboratory_hours > 0:
                lab_span = max(1, round(subj.laboratory_duration / slot_dur))
                lab_hours_per_session = max(1, lab_span * (slot_dur // 60 or 1))
                num_lab_sessions = max(
                    1, math.ceil(subj.weekly_laboratory_hours / lab_hours_per_session)
                )
                for _ in range(num_lab_sessions):
                    requirements.append(
                        SessionRequirement(
                            req_index=req_idx,
                            batch=batch,
                            subject=subj,
                            session_type="laboratory",
                            duration_minutes=lab_span * slot_dur,
                            slot_span=lab_span,
                            required_room_type=subj.required_lab_room_type or "Computer Laboratory",
                            required_equipment=all_equip,
                        )
                    )
                    req_idx += 1

    return requirements, batches, subjects, faculty_list, rooms, diagnostics


def is_faculty_available_for_window(
    faculty: Faculty, day_of_week: str, start_min: int, end_min: int
) -> bool:
    """Check whether faculty member is available across [start_min, end_min) on day_of_week."""
    if day_of_week in (faculty.unavailable_days or []):
        return False

    for blocked in faculty.unavailable_time_slots or []:
        if not isinstance(blocked, dict):
            continue
        if blocked.get("day_of_week", "").lower() == day_of_week.lower():
            from app.utils.time_utils import intervals_overlap, parse_time_minutes

            b_start = parse_time_minutes(blocked["start_time"])
            b_end = parse_time_minutes(blocked["end_time"])
            if intervals_overlap(start_min, end_min, b_start, b_end):
                return False

    windows = faculty.availability_windows or []
    if not windows:
        return True

    from app.utils.time_utils import intervals_overlap, parse_time_minutes

    # Explicit unavailability windows always block
    for w in windows:
        if w.day_of_week.lower() == day_of_week.lower() and not w.is_available:
            w_start = parse_time_minutes(w.start_time)
            w_end = parse_time_minutes(w.end_time)
            if intervals_overlap(start_min, end_min, w_start, w_end):
                return False

    # If positive availability windows exist, require coverage by at least one available window
    positive_windows = [w for w in windows if w.is_available]
    if positive_windows:
        day_positive = [w for w in positive_windows if w.day_of_week.lower() == day_of_week.lower()]
        if not day_positive:
            return False
        for w in day_positive:
            w_start = parse_time_minutes(w.start_time)
            w_end = parse_time_minutes(w.end_time)
            if w_start <= start_min and end_min <= w_end:
                return True
        return False

    return True


def is_room_available_for_window(
    room: Room, day_of_week: str, start_min: int, end_min: int
) -> bool:
    """Check whether room is operational and available across [start_min, end_min)."""
    if room.operational_status != "active":
        return False

    windows = room.availability_windows or []
    if not windows:
        return True

    from app.utils.time_utils import intervals_overlap, parse_time_minutes

    for w in windows:
        if w.day_of_week.lower() == day_of_week.lower() and not w.is_available:
            w_start = parse_time_minutes(w.start_time)
            w_end = parse_time_minutes(w.end_time)
            if intervals_overlap(start_min, end_min, w_start, w_end):
                return False

    positive_windows = [w for w in windows if w.is_available]
    if positive_windows:
        day_positive = [w for w in positive_windows if w.day_of_week.lower() == day_of_week.lower()]
        if not day_positive:
            return False
        for w in day_positive:
            w_start = parse_time_minutes(w.start_time)
            w_end = parse_time_minutes(w.end_time)
            if w_start <= start_min and end_min <= w_end:
                return True
        return False

    return True


def is_room_compatible(room: Room, req: SessionRequirement) -> bool:
    """Verify operational status, room type, batch capacity, and equipment requirements."""
    if room.operational_status != "active":
        return False
    if room.room_type != req.required_room_type:
        return False
    if room.capacity < req.batch.student_count:
        return False
    room_equip = {e.strip().lower() for e in (room.equipment or [])}
    for needed in req.required_equipment:
        if needed.strip().lower() not in room_equip:
            return False
    return True


def get_faculty_preference_weight(faculty: Faculty, day_of_week: str, start_min: int, end_min: int) -> int:
    """Return preference bonus/weight for faculty at a given window."""
    for w in faculty.availability_windows or []:
        if w.is_available and w.day_of_week.lower() == day_of_week.lower():
            from app.utils.time_utils import parse_time_minutes

            if parse_time_minutes(w.start_time) <= start_min and end_min <= parse_time_minutes(w.end_time):
                return w.preference_weight
    return 0

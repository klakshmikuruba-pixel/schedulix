from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models import (
    Batch,
    Faculty,
    FacultySubjectQualification,
    Room,
    Subject,
    Timetable,
    TimetableSession,
)
from app.scheduling.requirements import (
    LAB_ONLY_EQUIPMENT,
    is_faculty_available_for_window,
    is_room_available_for_window,
)
from app.scheduling.slot_builder import build_time_slots, find_consecutive_slot_group
from app.scheduling.validator import compute_quality_metrics, validate_timetable_independently
from app.schemas.scheduling import TimetableSessionUpdate
from app.services.audit_service import get_or_create_active_config, record_audit_log
from app.services.scheduling_service import create_version_snapshot, serialize_session
from app.utils.time_utils import intervals_overlap, normalize_day_name, parse_time_minutes


def resolve_active_timetable(db: Session, timetable_id: Optional[int] = None) -> Timetable:
    """Resolve an explicit timetable or pick the latest published -> validated -> draft timetable."""
    if timetable_id is not None:
        tt = db.get(Timetable, timetable_id)
        if not tt:
            raise NotFoundError("Timetable", timetable_id)
        return tt

    for status_pref in ("published", "validated", "draft"):
        tt = (
            db.query(Timetable)
            .filter(Timetable.status == status_pref)
            .order_by(Timetable.id.desc())
            .first()
        )
        if tt:
            return tt

    raise NotFoundError("Timetable", "latest")


def get_entity_timetable(
    db: Session, entity_type: str, entity_id: int, timetable_id: Optional[int] = None
) -> Dict[str, Any]:
    """Return sessions for a batch, faculty member, or room for a given/active timetable."""
    if entity_type == "batch" and not db.get(Batch, entity_id):
        raise NotFoundError("Batch", entity_id)
    if entity_type == "faculty" and not db.get(Faculty, entity_id):
        raise NotFoundError("Faculty", entity_id)
    if entity_type == "room" and not db.get(Room, entity_id):
        raise NotFoundError("Room", entity_id)

    tt = resolve_active_timetable(db, timetable_id)
    config = get_or_create_active_config(db)
    slots, working_days = build_time_slots(config)

    query = (
        db.query(TimetableSession)
        .options(
            joinedload(TimetableSession.batch).joinedload(Batch.department),
            joinedload(TimetableSession.subject),
            joinedload(TimetableSession.faculty),
            joinedload(TimetableSession.room),
        )
        .filter(
            TimetableSession.timetable_id == tt.id,
            TimetableSession.status != "cancelled",
        )
    )
    if entity_type == "batch":
        query = query.filter(TimetableSession.batch_id == entity_id)
    elif entity_type == "faculty":
        query = query.filter(TimetableSession.faculty_id == entity_id)
    elif entity_type == "room":
        query = query.filter(TimetableSession.room_id == entity_id)

    sessions = query.order_by(TimetableSession.day_of_week.asc(), TimetableSession.start_time.asc()).all()

    return {
        "timetable_id": tt.id,
        "timetable_name": tt.name,
        "timetable_status": tt.status,
        "timetable_version": tt.version,
        "working_days": working_days,
        "time_slots": [
            {
                "slot_id": s.slot_id,
                "day_of_week": s.day_of_week,
                "slot_index": s.slot_index,
                "start_time": s.start_time,
                "end_time": s.end_time,
                "period_block": s.period_block,
            }
            for s in slots
        ],
        "sessions": [serialize_session(s) for s in sessions],
    }


def find_valid_alternatives_for_session(
    db: Session,
    session: TimetableSession,
    limit: int = 8,
) -> List[Dict[str, Any]]:
    """Find valid alternative (day, time, room, faculty) assignments for a session."""
    config = get_or_create_active_config(db)
    slots, _ = build_time_slots(config)

    other_sessions = (
        db.query(TimetableSession)
        .filter(
            TimetableSession.timetable_id == session.timetable_id,
            TimetableSession.id != session.id,
            TimetableSession.status != "cancelled",
        )
        .all()
    )
    batch = db.get(Batch, session.batch_id)
    subj = db.get(Subject, session.subject_id)
    if not batch or not subj:
        return []

    qual_fac_ids = {
        q.faculty_id
        for q in db.query(FacultySubjectQualification)
        .filter(FacultySubjectQualification.subject_id == subj.id)
        .all()
    }
    faculties = (
        db.query(Faculty)
        .options(joinedload(Faculty.availability_windows))
        .filter(Faculty.id.in_(qual_fac_ids), Faculty.status == "active")
        .all()
        if qual_fac_ids
        else []
    )
    req_room_type = (
        subj.required_lab_room_type or "Computer Laboratory"
        if session.session_type == "laboratory"
        else subj.required_room_type
    )
    all_equip = list(subj.equipment_requirements or [])
    req_equip = (
        all_equip
        if session.session_type == "laboratory"
        else [e for e in all_equip if e.strip().lower() not in LAB_ONLY_EQUIPMENT]
    )

    rooms = (
        db.query(Room)
        .options(joinedload(Room.availability_windows))
        .filter(Room.operational_status == "active", Room.room_type == req_room_type)
        .all()
    )
    compat_rooms = [
        r
        for r in rooms
        if r.capacity >= batch.student_count
        and all(e.strip().lower() in {re.strip().lower() for re in (r.equipment or [])} for e in req_equip)
    ]

    # Prefer current faculty and current room first
    faculties.sort(key=lambda f: (0 if f.id == session.faculty_id else 1, f.id))
    compat_rooms.sort(key=lambda r: (0 if r.id == session.room_id else 1, r.id))

    alternatives: List[Dict[str, Any]] = []
    for sl in slots:
        grp = find_consecutive_slot_group(slots, sl.slot_id, session.slot_span)
        if not grp:
            continue
        day = grp[0].day_of_week
        s_min, e_min = grp[0].start_min, grp[-1].end_min
        # Batch must be free
        batch_busy = any(
            o.batch_id == session.batch_id
            and o.day_of_week == day
            and intervals_overlap(s_min, e_min, parse_time_minutes(o.start_time), parse_time_minutes(o.end_time))
            for o in other_sessions
        )
        if batch_busy:
            continue

        for fac in faculties:
            if not is_faculty_available_for_window(fac, day, s_min, e_min):
                continue
            fac_busy = any(
                o.faculty_id == fac.id
                and o.day_of_week == day
                and intervals_overlap(s_min, e_min, parse_time_minutes(o.start_time), parse_time_minutes(o.end_time))
                for o in other_sessions
            )
            if fac_busy:
                continue
            fac_mins = sum(o.duration_minutes for o in other_sessions if o.faculty_id == fac.id)
            if fac_mins + session.duration_minutes > fac.max_weekly_workload * 60:
                continue

            for rm in compat_rooms:
                if not is_room_available_for_window(rm, day, s_min, e_min):
                    continue
                rm_busy = any(
                    o.room_id == rm.id
                    and o.day_of_week == day
                    and intervals_overlap(s_min, e_min, parse_time_minutes(o.start_time), parse_time_minutes(o.end_time))
                    for o in other_sessions
                )
                if rm_busy:
                    continue

                alternatives.append(
                    {
                        "day_of_week": day,
                        "start_time": grp[0].start_time,
                        "end_time": grp[-1].end_time,
                        "room_id": rm.id,
                        "room_name": rm.name,
                        "faculty_id": fac.id,
                        "faculty_name": fac.name,
                    }
                )
                if len(alternatives) >= limit:
                    return alternatives
    return alternatives


def update_session_with_validation(
    db: Session,
    session_id: int,
    payload: TimetableSessionUpdate,
    commit: bool = True,
    actor: str = "admin",
) -> Dict[str, Any]:
    """Validate and apply a manual session edit on the backend; reject any conflict."""
    session = (
        db.query(TimetableSession)
        .options(
            joinedload(TimetableSession.batch),
            joinedload(TimetableSession.subject),
            joinedload(TimetableSession.faculty),
            joinedload(TimetableSession.room),
        )
        .filter(TimetableSession.id == session_id)
        .first()
    )
    if not session:
        raise NotFoundError("TimetableSession", session_id)

    timetable = db.get(Timetable, session.timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", session.timetable_id)

    config = get_or_create_active_config(db)
    slots, working_days = build_time_slots(config)
    slot_lookup = {(s.day_of_week, s.start_time): s for s in slots}

    target_day = normalize_day_name(payload.day_of_week) if payload.day_of_week else session.day_of_week
    target_start = payload.start_time or session.start_time
    target_room_id = payload.room_id if payload.room_id is not None else session.room_id
    target_faculty_id = payload.faculty_id if payload.faculty_id is not None else session.faculty_id

    errors: List[str] = []

    # 1. Institutional hours & consecutive slots
    start_slot = slot_lookup.get((target_day, target_start))
    if target_day not in working_days or start_slot is None:
        errors.append(
            f"Time slot {target_day} {target_start} is outside institutional working hours or falls on a break/holiday."
        )
        grp = []
        end_time = session.end_time
        start_min = parse_time_minutes(target_start)
        end_min = start_min + session.duration_minutes
    else:
        grp = find_consecutive_slot_group(slots, start_slot.slot_id, session.slot_span)
        if not grp:
            errors.append(
                f"Session requires {session.slot_span} consecutive slot(s) within the same working block without crossing lunch/breaks."
            )
            end_time = session.end_time
            start_min = start_slot.start_min
            end_min = start_min + session.duration_minutes
        else:
            end_time = grp[-1].end_time
            start_min = grp[0].start_min
            end_min = grp[-1].end_min

    # 2. Target room checks
    target_room = (
        db.query(Room)
        .options(joinedload(Room.availability_windows))
        .filter(Room.id == target_room_id)
        .first()
    )
    if not target_room:
        raise NotFoundError("Room", target_room_id)

    batch = session.batch
    subj = session.subject
    if target_room.operational_status != "active":
        errors.append(
            f"Room '{target_room.name}' has operational status '{target_room.operational_status}' and cannot be scheduled."
        )
    if batch and target_room.capacity < batch.student_count:
        errors.append(
            f"Capacity conflict: Room '{target_room.name}' holds {target_room.capacity}, but batch '{batch.name}' has {batch.student_count} students."
        )
    if subj:
        req_type = (
            subj.required_lab_room_type or "Computer Laboratory"
            if session.session_type == "laboratory"
            else subj.required_room_type
        )
        if target_room.room_type != req_type:
            errors.append(
                f"Room type mismatch: Session requires '{req_type}', but '{target_room.name}' is '{target_room.room_type}'."
            )
    if not is_room_available_for_window(target_room, target_day, start_min, end_min):
        errors.append(
            f"Room '{target_room.name}' is unavailable on {target_day} {target_start}-{end_time}."
        )

    # 3. Target faculty checks
    target_faculty = (
        db.query(Faculty)
        .options(joinedload(Faculty.availability_windows), joinedload(Faculty.qualifications))
        .filter(Faculty.id == target_faculty_id)
        .first()
    )
    if not target_faculty:
        raise NotFoundError("Faculty", target_faculty_id)
    if target_faculty.status != "active":
        errors.append(f"Faculty '{target_faculty.name}' is inactive.")
    qualified = any(q.subject_id == session.subject_id for q in target_faculty.qualifications)
    if not qualified:
        errors.append(
            f"Qualification conflict: '{target_faculty.name}' is not qualified to teach {subj.code if subj else session.subject_id}."
        )
    if not is_faculty_available_for_window(target_faculty, target_day, start_min, end_min):
        errors.append(
            f"Faculty availability conflict: '{target_faculty.name}' is unavailable on {target_day} {target_start}-{end_time}."
        )

    # 4. Pairwise conflicts against all other sessions in this timetable
    other_sessions = (
        db.query(TimetableSession)
        .options(
            joinedload(TimetableSession.batch),
            joinedload(TimetableSession.faculty),
            joinedload(TimetableSession.room),
            joinedload(TimetableSession.subject),
        )
        .filter(
            TimetableSession.timetable_id == session.timetable_id,
            TimetableSession.id != session.id,
            TimetableSession.status != "cancelled",
        )
        .all()
    )

    for other in other_sessions:
        if other.day_of_week != target_day:
            continue
        o_start = parse_time_minutes(other.start_time)
        o_end = parse_time_minutes(other.end_time)
        if not intervals_overlap(start_min, end_min, o_start, o_end):
            continue

        if other.faculty_id == target_faculty_id:
            errors.append(
                f"Faculty double-booking: '{target_faculty.name}' is already teaching "
                f"{other.subject.code if other.subject else ''} for {other.batch.name if other.batch else ''} "
                f"at {other.day_of_week} {other.start_time}-{other.end_time}."
            )
        if other.room_id == target_room_id:
            errors.append(
                f"Room double-booking: '{target_room.name}' is already occupied by "
                f"{other.batch.name if other.batch else ''} ({other.subject.code if other.subject else ''}) "
                f"at {other.day_of_week} {other.start_time}-{other.end_time}."
            )
        if other.batch_id == session.batch_id:
            errors.append(
                f"Batch double-booking: '{batch.name if batch else session.batch_id}' already has "
                f"{other.subject.code if other.subject else ''} in {other.room.name if other.room else ''} "
                f"at {other.day_of_week} {other.start_time}-{other.end_time}."
            )

    # Faculty workload limit check
    other_fac_mins = sum(
        o.duration_minutes for o in other_sessions if o.faculty_id == target_faculty_id
    )
    if other_fac_mins + session.duration_minutes > target_faculty.max_weekly_workload * 60:
        errors.append(
            f"Workload limit exceeded: Assigning this session brings '{target_faculty.name}' to "
            f"{(other_fac_mins + session.duration_minutes) / 60:.1f}h (max {target_faculty.max_weekly_workload}h)."
        )

    if errors:
        alternatives = find_valid_alternatives_for_session(db, session, limit=6)
        raise ConflictError(
            errors[0],
            details={
                "conflicts": errors,
                "alternatives": alternatives,
            },
        )

    # Apply valid edit
    session.day_of_week = target_day
    session.start_time = target_start
    session.end_time = end_time
    session.slot_index = start_slot.slot_index if start_slot else session.slot_index
    session.room_id = target_room_id
    session.faculty_id = target_faculty_id
    if payload.notes is not None:
        session.notes = payload.notes

    db.flush()

    all_sessions = (
        db.query(TimetableSession)
        .filter(TimetableSession.timetable_id == timetable.id, TimetableSession.status != "cancelled")
        .all()
    )
    validation = validate_timetable_independently(db, timetable, config, sessions_override=all_sessions)
    if not validation["is_valid"]:
        db.rollback()
        raise ValidationDomainError(
            f"Proposed timetable edit failed independent validation with {validation['hard_constraint_violations']} violation(s).",
            details=validation,
        )
    fac_map = {f.id: f for f in db.query(Faculty).all()}
    rooms_all = db.query(Room).all()
    metrics = compute_quality_metrics(all_sessions, config, fac_map, rooms_all)
    timetable.validation_summary = {**validation, **metrics}
    timetable.quality_score = metrics["quality_score"]
    timetable.soft_penalty = metrics["soft_penalty"]
    timetable.version += 1

    create_version_snapshot(
        db,
        timetable,
        action="edited",
        summary=f"Manual edit on session #{session.id} ({subj.code if subj else ''}) -> {target_day} {target_start}, {target_room.name}, {target_faculty.name}",
    )
    record_audit_log(
        db,
        "timetable_session",
        session.id,
        "manual_edit",
        f"Moved {batch.name if batch else ''} {subj.code if subj else ''} to {target_day} {target_start} in {target_room.name} with {target_faculty.name}",
        actor=actor,
    )
    if commit:
        db.commit()
    else:
        db.flush()

    refreshed = (
        db.query(TimetableSession)
        .options(
            joinedload(TimetableSession.batch).joinedload(Batch.department),
            joinedload(TimetableSession.subject),
            joinedload(TimetableSession.faculty),
            joinedload(TimetableSession.room),
        )
        .filter(TimetableSession.id == session.id)
        .first()
    )
    return {
        "session": serialize_session(refreshed),  # type: ignore[arg-type]
        "quality_score": timetable.quality_score,
        "validation": validation,
    }

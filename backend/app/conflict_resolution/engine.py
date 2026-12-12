from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models import (
    Batch,
    ConflictReport,
    Faculty,
    FacultySubjectQualification,
    InstitutionalConfiguration,
    ReschedulingRecommendation,
    Room,
    Subject,
    Timetable,
    TimetableSession,
    UnavailabilityReport,
)
from app.scheduling.requirements import (
    LAB_ONLY_EQUIPMENT,
    is_faculty_available_for_window,
    is_room_available_for_window,
)
from app.scheduling.slot_builder import TimeSlot, build_time_slots, find_consecutive_slot_group
from app.scheduling.validator import compute_quality_metrics, validate_timetable_independently
from app.schemas.conflicts import FacultyUnavailabilityRequest, RoomOutageRequest
from app.services.audit_service import get_or_create_active_config, record_audit_log
from app.services.scheduling_service import create_version_snapshot
from app.utils.time_utils import intervals_overlap, normalize_day_name, parse_time_minutes


def _serialize_session_brief(s: TimetableSession, fac_map: Dict[int, Faculty], room_map: Dict[int, Room], batch_map: Dict[int, Batch], subj_map: Dict[int, Subject]) -> Dict[str, Any]:
    return {
        "session_id": s.id,
        "batch_id": s.batch_id,
        "batch_name": batch_map[s.batch_id].name if s.batch_id in batch_map else str(s.batch_id),
        "subject_id": s.subject_id,
        "subject_code": subj_map[s.subject_id].code if s.subject_id in subj_map else str(s.subject_id),
        "subject_name": subj_map[s.subject_id].name if s.subject_id in subj_map else "",
        "faculty_id": s.faculty_id,
        "faculty_name": fac_map[s.faculty_id].name if s.faculty_id in fac_map else str(s.faculty_id),
        "room_id": s.room_id,
        "room_name": room_map[s.room_id].name if s.room_id in room_map else str(s.room_id),
        "day_of_week": s.day_of_week,
        "start_time": s.start_time,
        "end_time": s.end_time,
        "session_type": s.session_type,
    }


def _clone_session_as_temp(s: TimetableSession, overrides: Optional[Dict[str, Any]] = None) -> TimetableSession:
    clone = TimetableSession(
        id=s.id,
        timetable_id=s.timetable_id,
        batch_id=s.batch_id,
        subject_id=s.subject_id,
        faculty_id=s.faculty_id,
        room_id=s.room_id,
        day_of_week=s.day_of_week,
        start_time=s.start_time,
        end_time=s.end_time,
        duration_minutes=s.duration_minutes,
        session_type=s.session_type,
        slot_index=s.slot_index,
        slot_span=s.slot_span,
        is_locked=s.is_locked,
        status=s.status,
    )
    if overrides:
        for k, v in overrides.items():
            setattr(clone, k, v)
    return clone


def _blocked_by_unavailability(
    report: Optional[UnavailabilityReport],
    day_of_week: str,
    start_min: int,
    end_min: int,
    faculty_id: int,
    room_id: int,
) -> bool:
    if report is None:
        return False
    if day_of_week != report.day_of_week:
        return False
    r_start = parse_time_minutes(report.start_time)
    r_end = parse_time_minutes(report.end_time)
    if not intervals_overlap(start_min, end_min, r_start, r_end):
        return False
    if report.report_type == "faculty" and report.faculty_id == faculty_id:
        return True
    if report.report_type == "room" and report.room_id == room_id:
        return True
    return False


def _compute_disruption_metrics(
    original_sessions: List[TimetableSession],
    proposed_sessions: List[TimetableSession],
    affected_ids: Set[int],
    config: InstitutionalConfiguration,
    fac_map: Dict[int, Faculty],
    rooms: List[Room],
) -> Tuple[float, Dict[str, Any]]:
    orig_by_id = {s.id: s for s in original_sessions}
    before_metrics = compute_quality_metrics(original_sessions, config, fac_map, rooms)
    after_metrics = compute_quality_metrics(proposed_sessions, config, fac_map, rooms)

    moved_time_sessions = 0
    room_changes = 0
    faculty_changes = 0
    affected_faculty_ids: Set[int] = set()
    affected_batch_ids: Set[int] = set()
    unaffected_moved = 0
    time_deviation_minutes = 0

    day_order = {
        d: i
        for i, d in enumerate(
            config.working_days or ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
        )
    }

    for prop in proposed_sessions:
        orig = orig_by_id.get(prop.id)
        if not orig:
            continue
        time_changed = (orig.day_of_week != prop.day_of_week) or (orig.start_time != prop.start_time)
        room_changed = orig.room_id != prop.room_id
        fac_changed = orig.faculty_id != prop.faculty_id

        if time_changed or room_changed or fac_changed:
            if prop.id not in affected_ids:
                unaffected_moved += 1
            if time_changed:
                moved_time_sessions += 1
                affected_batch_ids.add(prop.batch_id)
                day_diff = abs(day_order.get(prop.day_of_week, 0) - day_order.get(orig.day_of_week, 0))
                min_diff = abs(parse_time_minutes(prop.start_time) - parse_time_minutes(orig.start_time))
                time_deviation_minutes += day_diff * 120 + min_diff
            if room_changed:
                room_changes += 1
            if fac_changed:
                faculty_changes += 1
                affected_faculty_ids.add(orig.faculty_id)
                affected_faculty_ids.add(prop.faculty_id)
            else:
                affected_faculty_ids.add(prop.faculty_id)

    idle_gap_delta = max(
        0, after_metrics["total_student_idle_gaps"] - before_metrics["total_student_idle_gaps"]
    )
    workload_imbalance_delta = max(
        0.0, round(before_metrics["faculty_workload_score"] - after_metrics["faculty_workload_score"], 2)
    )

    weights = config.disruption_weights or {}
    score = (
        moved_time_sessions * float(weights.get("moved_sessions", 25))
        + len(affected_faculty_ids) * float(weights.get("affected_faculty", 20))
        + len(affected_batch_ids) * float(weights.get("affected_batches", 20))
        + room_changes * float(weights.get("room_changes", 10))
        + idle_gap_delta * float(weights.get("student_idle_gaps", 10))
        + workload_imbalance_delta * float(weights.get("workload_imbalance", 8))
        + (time_deviation_minutes / 60.0) * float(weights.get("time_deviation", 7))
        + unaffected_moved * 35.0
    )

    return round(score, 2), {
        "moved_sessions": moved_time_sessions,
        "faculty_changes": faculty_changes,
        "affected_faculty": len(affected_faculty_ids),
        "affected_batches": len(affected_batch_ids),
        "room_changes": room_changes,
        "unaffected_sessions_moved": unaffected_moved,
        "unchanged_sessions": len(original_sessions) - len(
            [
                p
                for p in proposed_sessions
                if (
                    orig_by_id[p.id].day_of_week != p.day_of_week
                    or orig_by_id[p.id].start_time != p.start_time
                    or orig_by_id[p.id].room_id != p.room_id
                    or orig_by_id[p.id].faculty_id != p.faculty_id
                )
            ]
        ),
        "idle_gap_delta": idle_gap_delta,
        "workload_imbalance_delta": workload_imbalance_delta,
        "time_deviation_minutes": time_deviation_minutes,
        "before_quality_score": before_metrics["quality_score"],
        "after_quality_score": after_metrics["quality_score"],
    }


def _find_candidate_assignments_for_session(
    session: TimetableSession,
    other_sessions: List[TimetableSession],
    slots: List[TimeSlot],
    fac_map: Dict[int, Faculty],
    room_map: Dict[int, Room],
    batch_map: Dict[int, Batch],
    subj_map: Dict[int, Subject],
    qual_by_subj: Dict[int, Set[int]],
    unavail_report: Optional[UnavailabilityReport],
    same_slot_only: bool = False,
) -> List[Dict[str, Any]]:
    """Enumerate valid candidate (slot_group, faculty, room) options for one session."""
    batch = batch_map[session.batch_id]
    subj = subj_map[session.subject_id]
    elig_fac_ids = qual_by_subj.get(subj.id, set())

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

    compat_rooms = [
        r
        for r in room_map.values()
        if r.operational_status == "active"
        and r.room_type == req_room_type
        and r.capacity >= batch.student_count
        and all(e.strip().lower() in {re.strip().lower() for re in (r.equipment or [])} for e in req_equip)
    ]

    # Sort to prefer keeping original room / original faculty / same day
    compat_rooms.sort(key=lambda r: (0 if r.id == session.room_id else 1, r.capacity, r.id))
    elig_facs = [fac_map[fid] for fid in elig_fac_ids if fid in fac_map and fac_map[fid].status == "active"]
    elig_facs.sort(key=lambda f: (0 if f.id == session.faculty_id else 1, f.id))

    slot_groups: List[List[TimeSlot]] = []
    for sl in slots:
        grp = find_consecutive_slot_group(slots, sl.slot_id, session.slot_span)
        if not grp:
            continue
        if same_slot_only and (
            grp[0].day_of_week != session.day_of_week or grp[0].start_time != session.start_time
        ):
            continue
        slot_groups.append(grp)

    # Order slot groups: same slot -> same day -> nearest day
    slot_groups.sort(
        key=lambda g: (
            0 if (g[0].day_of_week == session.day_of_week and g[0].start_time == session.start_time) else 1,
            0 if g[0].day_of_week == session.day_of_week else 1,
            abs(g[0].start_min - parse_time_minutes(session.start_time)),
            g[0].slot_id,
        )
    )

    candidates: List[Dict[str, Any]] = []
    for grp in slot_groups:
        day = grp[0].day_of_week
        s_min, e_min = grp[0].start_min, grp[-1].end_min
        batch_busy = any(
            o.batch_id == session.batch_id
            and o.day_of_week == day
            and intervals_overlap(s_min, e_min, parse_time_minutes(o.start_time), parse_time_minutes(o.end_time))
            for o in other_sessions
        )
        if batch_busy:
            continue

        for fac in elig_facs:
            if _blocked_by_unavailability(unavail_report, day, s_min, e_min, fac.id, -1):
                continue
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
                if _blocked_by_unavailability(unavail_report, day, s_min, e_min, -1, rm.id):
                    continue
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

                candidates.append(
                    {
                        "day_of_week": day,
                        "start_time": grp[0].start_time,
                        "end_time": grp[-1].end_time,
                        "slot_index": grp[0].slot_index,
                        "faculty_id": fac.id,
                        "room_id": rm.id,
                    }
                )
                if len(candidates) >= 25:
                    return candidates
    return candidates


def generate_recommendations_for_conflict(
    db: Session, conflict_id: int, max_recommendations: int = 5
) -> List[ReschedulingRecommendation]:
    """
    Generate, validate against the full timetable, score, and rank minimal-disruption
    rescheduling proposals for a ConflictReport.
    """
    from app.models import ReschedulingRecommendation

    conflict = db.get(ConflictReport, conflict_id)
    if not conflict:
        raise NotFoundError("ConflictReport", conflict_id)

    timetable = db.get(Timetable, conflict.timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", conflict.timetable_id)

    unavail_report = (
        db.get(UnavailabilityReport, conflict.unavailability_report_id)
        if conflict.unavailability_report_id
        else None
    )

    config = get_or_create_active_config(db)
    slots, _ = build_time_slots(config)

    all_sessions = (
        db.query(TimetableSession)
        .filter(TimetableSession.timetable_id == timetable.id, TimetableSession.status != "cancelled")
        .order_by(TimetableSession.id.asc())
        .all()
    )
    fac_map = {
        f.id: f
        for f in db.query(Faculty)
        .options(joinedload(Faculty.availability_windows), joinedload(Faculty.qualifications))
        .all()
    }
    room_map = {
        r.id: r for r in db.query(Room).options(joinedload(Room.availability_windows)).all()
    }
    batch_map = {b.id: b for b in db.query(Batch).all()}
    subj_map = {s.id: s for s in db.query(Subject).all()}
    qual_by_subj: Dict[int, Set[int]] = {}
    for q in db.query(FacultySubjectQualification).all():
        qual_by_subj.setdefault(q.subject_id, set()).add(q.faculty_id)

    affected_ids = list(conflict.affected_session_ids or [])
    affected_set = set(affected_ids)
    affected_sessions = [s for s in all_sessions if s.id in affected_set]

    if not affected_sessions:
        return []

    # Remove previous pending recommendations for this conflict before regenerating
    db.query(ReschedulingRecommendation).filter(
        ReschedulingRecommendation.conflict_report_id == conflict.id,
        ReschedulingRecommendation.status == "pending",
    ).delete()

    # Search valid combined assignments for all affected sessions via bounded backtracking
    solutions: List[Dict[int, Dict[str, Any]]] = []
    seen_signatures: Set[Tuple[Tuple[int, str, str, int, int], ...]] = set()

    def backtrack(idx: int, current_sessions: List[TimetableSession], chosen: Dict[int, Dict[str, Any]]) -> None:
        if len(solutions) >= 24:
            return
        if idx == len(affected_sessions):
            sig = tuple(
                sorted(
                    (sid, ch["day_of_week"], ch["start_time"], ch["faculty_id"], ch["room_id"])
                    for sid, ch in chosen.items()
                )
            )
            if sig not in seen_signatures:
                seen_signatures.add(sig)
                solutions.append(deepcopy(chosen))
            return

        sess = affected_sessions[idx]
        others = [s for s in current_sessions if s.id != sess.id]

        # Prioritize same-slot swap first, then broader options
        cands = _find_candidate_assignments_for_session(
            sess, others, slots, fac_map, room_map, batch_map, subj_map, qual_by_subj, unavail_report
        )
        # Keep diverse top options so multiple distinct solutions are explored
        diverse_cands: List[Dict[str, Any]] = []
        seen_modes: Set[Tuple[str, str, int, int]] = set()
        for c in cands:
            key = (c["day_of_week"], c["start_time"], c["faculty_id"], c["room_id"])
            if key not in seen_modes:
                seen_modes.add(key)
                diverse_cands.append(c)
            if len(diverse_cands) >= (8 if len(affected_sessions) == 1 else 4):
                break

        for c in diverse_cands:
            updated = _clone_session_as_temp(sess, c)
            next_sessions = others + [updated]
            chosen[sess.id] = c
            backtrack(idx + 1, next_sessions, chosen)
            chosen.pop(sess.id, None)

    backtrack(0, [_clone_session_as_temp(s) for s in all_sessions], {})

    ranked_proposals: List[Tuple[float, Dict[str, Any], List[Dict[str, Any]], str]] = []
    orig_by_id = {s.id: s for s in all_sessions}
    rooms_list = list(room_map.values())

    for sol in solutions:
        proposed_sessions = [
            _clone_session_as_temp(s, sol[s.id]) if s.id in sol else _clone_session_as_temp(s)
            for s in all_sessions
        ]
        # Independent full-timetable ripple validation
        validation = validate_timetable_independently(
            db, timetable, config, sessions_override=proposed_sessions
        )
        if not validation["is_valid"]:
            continue

        # Ensure none of the newly proposed assignments violate the unavailability report
        if any(
            _blocked_by_unavailability(
                unavail_report,
                ps.day_of_week,
                parse_time_minutes(ps.start_time),
                parse_time_minutes(ps.end_time),
                ps.faculty_id,
                ps.room_id,
            )
            for ps in proposed_sessions
            if ps.id in sol
        ):
            continue

        score, ripple_metrics = _compute_disruption_metrics(
            all_sessions, proposed_sessions, affected_set, config, fac_map, rooms_list
        )

        changes: List[Dict[str, Any]] = []
        explanations: List[str] = []
        for sid, ch in sol.items():
            orig = orig_by_id[sid]
            orig_brief = _serialize_session_brief(orig, fac_map, room_map, batch_map, subj_map)
            prop_temp = _clone_session_as_temp(orig, ch)
            prop_brief = _serialize_session_brief(prop_temp, fac_map, room_map, batch_map, subj_map)

            change_types = []
            if orig.day_of_week != ch["day_of_week"] or orig.start_time != ch["start_time"]:
                change_types.append("time_shift")
            if orig.room_id != ch["room_id"]:
                change_types.append("room_swap")
            if orig.faculty_id != ch["faculty_id"]:
                change_types.append("faculty_replacement")

            changes.append(
                {
                    "session_id": sid,
                    "original": orig_brief,
                    "proposed": prop_brief,
                    "change_type": "+".join(change_types) or "reassigned",
                }
            )
            explanations.append(
                f"{orig_brief['batch_name']} {orig_brief['subject_code']}: "
                f"{prop_brief['day_of_week']} {prop_brief['start_time']}-{prop_brief['end_time']} | "
                f"Room {prop_brief['room_name']} | {prop_brief['faculty_name']}"
            )

        summary_reason = (
            f"Disruption score {score}: {ripple_metrics['moved_sessions']} time move(s), "
            f"{ripple_metrics['faculty_changes']} faculty swap(s), "
            f"{ripple_metrics['room_changes']} room change(s), "
            f"{ripple_metrics['unchanged_sessions']} unaffected sessions preserved. "
            + " ; ".join(explanations)
        )
        ranked_proposals.append((score, ripple_metrics, changes, summary_reason))

    ranked_proposals.sort(key=lambda item: (item[0], -item[1]["after_quality_score"]))
    top_proposals = ranked_proposals[:max_recommendations]

    created: List[ReschedulingRecommendation] = []
    for idx, (score, ripple, changes, explanation) in enumerate(top_proposals, start=1):
        rec = ReschedulingRecommendation(
            conflict_report_id=conflict.id,
            timetable_id=timetable.id,
            rank=idx,
            disruption_score=score,
            explanation=explanation,
            proposed_changes=changes,
            ripple_metrics=ripple,
            validation_passed=True,
            status="pending",
        )
        db.add(rec)
        created.append(rec)

    db.commit()
    for rec in created:
        db.refresh(rec)
    return created


def report_faculty_unavailability(
    db: Session, payload: FacultyUnavailabilityRequest
) -> ConflictReport:
    """Record faculty unavailability, identify affected sessions, and generate ranked recommendations."""
    timetable = db.get(Timetable, payload.timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", payload.timetable_id)
    faculty = db.get(Faculty, payload.faculty_id)
    if not faculty:
        raise NotFoundError("Faculty", payload.faculty_id)

    day = normalize_day_name(payload.day_of_week)
    s_min = parse_time_minutes(payload.start_time)
    e_min = parse_time_minutes(payload.end_time)
    if s_min >= e_min:
        raise ValidationDomainError("Unavailability end_time must be after start_time.")

    unavail = UnavailabilityReport(
        report_type="faculty",
        faculty_id=faculty.id,
        timetable_id=timetable.id,
        day_of_week=day,
        start_time=payload.start_time,
        end_time=payload.end_time,
        effective_date=payload.effective_date,
        reason=payload.reason,
        status="active",
    )
    db.add(unavail)
    db.flush()

    sessions = (
        db.query(TimetableSession)
        .filter(
            TimetableSession.timetable_id == timetable.id,
            TimetableSession.faculty_id == faculty.id,
            TimetableSession.day_of_week == day,
            TimetableSession.status != "cancelled",
        )
        .all()
    )
    affected = [
        s
        for s in sessions
        if intervals_overlap(s_min, e_min, parse_time_minutes(s.start_time), parse_time_minutes(s.end_time))
    ]

    conflict = ConflictReport(
        timetable_id=timetable.id,
        unavailability_report_id=unavail.id,
        conflict_type="faculty_unavailability",
        severity="high" if affected else "low",
        title=f"Faculty Unavailability: {faculty.name} ({day} {payload.start_time}-{payload.end_time})",
        description=f"{faculty.name} reported unavailable on {day} {payload.start_time}-{payload.end_time}. Reason: {payload.reason}. {len(affected)} session(s) affected.",
        affected_session_ids=[s.id for s in affected],
        status="open" if affected else "resolved",
        resolution_notes=None if affected else "No scheduled sessions overlapped this window.",
    )
    db.add(conflict)
    db.flush()

    record_audit_log(
        db,
        "conflict",
        conflict.id,
        "faculty_unavailability",
        conflict.title,
        {"affected_sessions": len(affected), "faculty_id": faculty.id},
    )
    db.commit()

    if affected:
        generate_recommendations_for_conflict(db, conflict.id)

    db.refresh(conflict)
    return conflict


def report_room_outage(db: Session, payload: RoomOutageRequest) -> ConflictReport:
    """Record room/lab outage, identify affected sessions, and generate ranked recommendations."""
    timetable = db.get(Timetable, payload.timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", payload.timetable_id)
    room = db.get(Room, payload.room_id)
    if not room:
        raise NotFoundError("Room", payload.room_id)

    day = normalize_day_name(payload.day_of_week)
    s_min = parse_time_minutes(payload.start_time)
    e_min = parse_time_minutes(payload.end_time)
    if s_min >= e_min:
        raise ValidationDomainError("Room outage end_time must be after start_time.")

    unavail = UnavailabilityReport(
        report_type="room",
        room_id=room.id,
        timetable_id=timetable.id,
        day_of_week=day,
        start_time=payload.start_time,
        end_time=payload.end_time,
        effective_date=payload.effective_date,
        reason=payload.reason,
        status="active",
    )
    db.add(unavail)
    db.flush()

    sessions = (
        db.query(TimetableSession)
        .filter(
            TimetableSession.timetable_id == timetable.id,
            TimetableSession.room_id == room.id,
            TimetableSession.day_of_week == day,
            TimetableSession.status != "cancelled",
        )
        .all()
    )
    affected = [
        s
        for s in sessions
        if intervals_overlap(s_min, e_min, parse_time_minutes(s.start_time), parse_time_minutes(s.end_time))
    ]

    conflict = ConflictReport(
        timetable_id=timetable.id,
        unavailability_report_id=unavail.id,
        conflict_type="room_outage",
        severity="high" if affected else "low",
        title=f"Room Outage: {room.name} ({day} {payload.start_time}-{payload.end_time})",
        description=f"Room {room.name} ({room.room_type}) reported unavailable on {day} {payload.start_time}-{payload.end_time}. Reason: {payload.reason}. {len(affected)} session(s) affected.",
        affected_session_ids=[s.id for s in affected],
        status="open" if affected else "resolved",
        resolution_notes=None if affected else "No scheduled sessions overlapped this outage window.",
    )
    db.add(conflict)
    db.flush()

    record_audit_log(
        db,
        "conflict",
        conflict.id,
        "room_outage",
        conflict.title,
        {"affected_sessions": len(affected), "room_id": room.id},
    )
    db.commit()

    if affected:
        generate_recommendations_for_conflict(db, conflict.id)

    db.refresh(conflict)
    return conflict


def approve_recommendation(db: Session, recommendation_id: int) -> Dict[str, Any]:
    """Validate and apply an approved minimal-disruption recommendation to the live timetable."""
    from app.models import ReschedulingRecommendation

    rec = db.get(ReschedulingRecommendation, recommendation_id)
    if not rec:
        raise NotFoundError("ReschedulingRecommendation", recommendation_id)
    if rec.status == "approved":
        raise ConflictError("This recommendation has already been approved and applied.")

    conflict = db.get(ConflictReport, rec.conflict_report_id)
    timetable = db.get(Timetable, rec.timetable_id)
    if not conflict or not timetable:
        raise NotFoundError("Timetable", rec.timetable_id)

    config = get_or_create_active_config(db)
    slots, _ = build_time_slots(config)
    slot_lookup = {(s.day_of_week, s.start_time): s for s in slots}

    for ch in rec.proposed_changes:
        sess = db.get(TimetableSession, ch["session_id"])
        if not sess:
            raise NotFoundError("TimetableSession", ch["session_id"])
        prop = ch["proposed"]
        sess.day_of_week = prop["day_of_week"]
        sess.start_time = prop["start_time"]
        sess.end_time = prop["end_time"]
        sess.faculty_id = prop["faculty_id"]
        sess.room_id = prop["room_id"]
        sess.status = "rescheduled"
        matched_slot = slot_lookup.get((prop["day_of_week"], prop["start_time"]))
        if matched_slot:
            sess.slot_index = matched_slot.slot_index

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
            "Recommendation could not be applied because independent validation failed.",
            details=validation,
        )

    fac_map = {f.id: f for f in db.query(Faculty).all()}
    rooms = db.query(Room).all()
    metrics = compute_quality_metrics(all_sessions, config, fac_map, rooms)

    timetable.validation_summary = {**validation, **metrics}
    timetable.quality_score = metrics["quality_score"]
    timetable.soft_penalty = metrics["soft_penalty"]
    timetable.version += 1

    rec.status = "approved"
    rec.applied_at = datetime.now(timezone.utc)
    conflict.status = "resolved"
    conflict.resolution_notes = f"Resolved by applying recommendation #{rec.rank} (disruption score {rec.disruption_score})."

    if conflict.unavailability_report_id:
        unavail = db.get(UnavailabilityReport, conflict.unavailability_report_id)
        if unavail:
            unavail.status = "resolved"

    # Supersede sibling pending recommendations
    db.query(ReschedulingRecommendation).filter(
        ReschedulingRecommendation.conflict_report_id == conflict.id,
        ReschedulingRecommendation.id != rec.id,
        ReschedulingRecommendation.status == "pending",
    ).update({ReschedulingRecommendation.status: "rejected"})

    create_version_snapshot(
        db,
        timetable,
        action="rescheduled",
        summary=f"Applied conflict resolution #{rec.id} for '{conflict.title}'",
    )
    record_audit_log(
        db,
        "recommendation",
        rec.id,
        "approve",
        f"Approved rescheduling recommendation #{rec.rank} for conflict '{conflict.title}'",
        {"disruption_score": rec.disruption_score, "changes": len(rec.proposed_changes)},
    )
    db.commit()
    db.refresh(rec)

    return {
        "recommendation_id": rec.id,
        "conflict_id": conflict.id,
        "timetable_id": timetable.id,
        "status": "approved",
        "quality_score": timetable.quality_score,
        "validation": validation,
    }


def reject_recommendation(db: Session, recommendation_id: int) -> Dict[str, Any]:
    from app.models import ReschedulingRecommendation

    rec = db.get(ReschedulingRecommendation, recommendation_id)
    if not rec:
        raise NotFoundError("ReschedulingRecommendation", recommendation_id)
    if rec.status == "approved":
        raise ConflictError("Cannot reject a recommendation that has already been approved.")
    rec.status = "rejected"
    record_audit_log(
        db,
        "recommendation",
        rec.id,
        "reject",
        f"Rejected rescheduling recommendation #{rec.id}",
    )
    db.commit()
    return {"recommendation_id": rec.id, "status": "rejected"}

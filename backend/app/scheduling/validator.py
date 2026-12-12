from collections import defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session, joinedload

from app.models import (
    Batch,
    Faculty,
    FacultySubjectQualification,
    InstitutionalConfiguration,
    Room,
    Subject,
    Timetable,
    TimetableSession,
)
from app.scheduling.requirements import (
    generate_session_requirements,
    is_faculty_available_for_window,
    is_room_available_for_window,
    is_room_compatible,
)
from app.scheduling.slot_builder import build_time_slots, find_consecutive_slot_group
from app.utils.time_utils import intervals_overlap, parse_time_minutes


def compute_quality_metrics(
    sessions: List[TimetableSession],
    config: InstitutionalConfiguration,
    faculty_map: Dict[int, Faculty],
    rooms: List[Room],
) -> Dict[str, Any]:
    """
    Compute deterministic quality score (0-100) and soft-constraint sub-scores
    for any valid timetable.
    """
    if not sessions:
        return {
            "quality_score": 0.0,
            "soft_penalty": 0.0,
            "student_gap_score": 0.0,
            "faculty_workload_score": 0.0,
            "room_utilization_score": 0.0,
            "schedule_distribution_score": 0.0,
            "total_student_idle_gaps": 0,
            "faculty_consecutive_fatigue_count": 0,
            "room_change_count": 0,
        }

    slots, _ = build_time_slots(config)
    slot_lookup = {(s.day_of_week, s.start_time): s for s in slots}

    # 1. Student idle gaps per batch per day
    batch_day_slots: Dict[Tuple[int, str], Set[int]] = defaultdict(set)
    # 2. Faculty occupied slots per day
    fac_day_slots: Dict[Tuple[int, str], Set[int]] = defaultdict(set)
    # 3. Faculty total hours
    fac_minutes: Dict[int, int] = defaultdict(int)
    # 4. Batch-Subject room diversity
    batch_subj_rooms: Dict[Tuple[int, int], Set[int]] = defaultdict(set)
    # 5. Batch-Subject daily spread
    batch_subj_day_counts: Dict[Tuple[int, int, str], int] = defaultdict(int)
    # 6. Room hours
    room_minutes: Dict[int, int] = defaultdict(int)

    for s in sessions:
        if s.status == "cancelled":
            continue
        matched_slot = slot_lookup.get((s.day_of_week, s.start_time))
        if matched_slot:
            for offset in range(s.slot_span):
                batch_day_slots[(s.batch_id, s.day_of_week)].add(matched_slot.slot_index + offset)
                fac_day_slots[(s.faculty_id, s.day_of_week)].add(matched_slot.slot_index + offset)
        fac_minutes[s.faculty_id] += s.duration_minutes
        room_minutes[s.room_id] += s.duration_minutes
        if s.session_type == "lecture":
            batch_subj_rooms[(s.batch_id, s.subject_id)].add(s.room_id)
        batch_subj_day_counts[(s.batch_id, s.subject_id, s.day_of_week)] += 1

    total_idle_gaps = 0
    for (_, _), idx_set in batch_day_slots.items():
        if len(idx_set) >= 2:
            lo, hi = min(idx_set), max(idx_set)
            for k in range(lo + 1, hi):
                if k not in idx_set:
                    total_idle_gaps += 1

    fatigue_count = 0
    for (_, _), idx_set in fac_day_slots.items():
        sorted_idx = sorted(idx_set)
        streak = 1
        for i in range(1, len(sorted_idx)):
            if sorted_idx[i] == sorted_idx[i - 1] + 1:
                streak += 1
                if streak >= 3:
                    fatigue_count += 1
            else:
                streak = 1

    room_changes = sum(max(0, len(rm_set) - 1) for rm_set in batch_subj_rooms.values())
    same_day_repeats = sum(max(0, cnt - 1) for cnt in batch_subj_day_counts.values())

    # Sub-scores (0-100)
    student_gap_score = max(0.0, round(100.0 - total_idle_gaps * 5.0, 2))

    active_fac_loads = [
        (fac_minutes.get(fid, 0) / 60.0) / max(1, fac.max_weekly_workload)
        for fid, fac in faculty_map.items()
        if fac.status == "active"
    ]
    if active_fac_loads:
        mean_load = sum(active_fac_loads) / len(active_fac_loads)
        variance = sum((x - mean_load) ** 2 for x in active_fac_loads) / len(active_fac_loads)
        std_dev = variance ** 0.5
        faculty_workload_score = max(0.0, round(100.0 - std_dev * 100.0 - fatigue_count * 4.0, 2))
    else:
        faculty_workload_score = 100.0

    total_available_room_minutes = max(1, len(rooms) * len(slots) * config.slot_duration_minutes)
    used_room_minutes = sum(room_minutes.values())
    util_ratio = used_room_minutes / total_available_room_minutes
    # Ideal institutional room utilization is balanced (around 30-75%); score rewards usage + low room changes
    room_utilization_score = max(
        0.0, min(100.0, round(50.0 + util_ratio * 60.0 - room_changes * 3.0, 2))
    )

    schedule_distribution_score = max(0.0, round(100.0 - same_day_repeats * 6.0, 2))

    weights = config.solver_weights or {}
    soft_penalty = round(
        total_idle_gaps * weights.get("student_idle_gaps", 10)
        + fatigue_count * weights.get("faculty_consecutive_fatigue", 8)
        + room_changes * weights.get("room_changes", 5)
        + same_day_repeats * weights.get("weekly_distribution", 7),
        2,
    )

    quality_score = round(
        0.35 * student_gap_score
        + 0.25 * faculty_workload_score
        + 0.20 * room_utilization_score
        + 0.20 * schedule_distribution_score,
        2,
    )

    return {
        "quality_score": quality_score,
        "soft_penalty": soft_penalty,
        "student_gap_score": student_gap_score,
        "faculty_workload_score": faculty_workload_score,
        "room_utilization_score": room_utilization_score,
        "schedule_distribution_score": schedule_distribution_score,
        "total_student_idle_gaps": total_idle_gaps,
        "faculty_consecutive_fatigue_count": fatigue_count,
        "room_change_count": room_changes,
        "same_day_repeat_count": same_day_repeats,
    }


def validate_timetable_independently(
    db: Session,
    timetable: Timetable,
    config: InstitutionalConfiguration,
    sessions_override: Optional[List[TimetableSession]] = None,
) -> Dict[str, Any]:
    """
    Independently verify every hard scheduling constraint on a timetable without trusting solver flags.
    """
    sessions = (
        sessions_override
        if sessions_override is not None
        else db.query(TimetableSession)
        .filter(TimetableSession.timetable_id == timetable.id, TimetableSession.status != "cancelled")
        .all()
    )

    batches = {b.id: b for b in db.query(Batch).options(joinedload(Batch.semester)).all()}
    subjects = {
        s.id: s
        for s in db.query(Subject)
        .options(joinedload(Subject.qualifications))
        .all()
    }
    faculty_map = {
        f.id: f
        for f in db.query(Faculty)
        .options(joinedload(Faculty.availability_windows), joinedload(Faculty.qualifications))
        .all()
    }
    rooms = {
        r.id: r for r in db.query(Room).options(joinedload(Room.availability_windows)).all()
    }
    qual_pairs = {
        (q.faculty_id, q.subject_id) for q in db.query(FacultySubjectQualification).all()
    }

    slots, working_days = build_time_slots(config)
    slot_lookup = {(s.day_of_week, s.start_time): s for s in slots}

    violations: List[Dict[str, Any]] = []
    counts = {
        "faculty_conflicts": 0,
        "room_conflicts": 0,
        "batch_conflicts": 0,
        "capacity_violations": 0,
        "qualification_violations": 0,
        "availability_violations": 0,
        "workload_violations": 0,
        "requirement_violations": 0,
        "lab_continuity_violations": 0,
        "institutional_hour_violations": 0,
        "inactive_room_violations": 0,
    }

    # Pairwise overlap checks for faculty, room, batch
    n = len(sessions)
    for i in range(n):
        si = sessions[i]
        s_i_min = parse_time_minutes(si.start_time)
        e_i_min = parse_time_minutes(si.end_time)
        for j in range(i + 1, n):
            sj = sessions[j]
            if si.day_of_week != sj.day_of_week:
                continue
            s_j_min = parse_time_minutes(sj.start_time)
            e_j_min = parse_time_minutes(sj.end_time)
            if not intervals_overlap(s_i_min, e_i_min, s_j_min, e_j_min):
                continue

            if si.faculty_id == sj.faculty_id:
                counts["faculty_conflicts"] += 1
                fac = faculty_map.get(si.faculty_id)
                violations.append(
                    {
                        "type": "faculty_conflict",
                        "message": f"Faculty '{fac.name if fac else si.faculty_id}' double-booked on {si.day_of_week} ({si.start_time}-{si.end_time} overlaps {sj.start_time}-{sj.end_time}).",
                        "session_ids": [si.id, sj.id],
                    }
                )
            if si.room_id == sj.room_id:
                counts["room_conflicts"] += 1
                rm = rooms.get(si.room_id)
                violations.append(
                    {
                        "type": "room_conflict",
                        "message": f"Room '{rm.name if rm else si.room_id}' double-booked on {si.day_of_week} ({si.start_time}-{si.end_time} overlaps {sj.start_time}-{sj.end_time}).",
                        "session_ids": [si.id, sj.id],
                    }
                )
            if si.batch_id == sj.batch_id:
                counts["batch_conflicts"] += 1
                bt = batches.get(si.batch_id)
                violations.append(
                    {
                        "type": "batch_conflict",
                        "message": f"Batch '{bt.name if bt else si.batch_id}' double-booked on {si.day_of_week} ({si.start_time}-{si.end_time} overlaps {sj.start_time}-{sj.end_time}).",
                        "session_ids": [si.id, sj.id],
                    }
                )

    faculty_weekly_minutes: Dict[int, int] = defaultdict(int)
    scheduled_counts: Dict[Tuple[int, int, str], int] = defaultdict(int)

    for sess in sessions:
        batch = batches.get(sess.batch_id)
        subj = subjects.get(sess.subject_id)
        fac = faculty_map.get(sess.faculty_id)
        room = rooms.get(sess.room_id)

        s_min = parse_time_minutes(sess.start_time)
        e_min = parse_time_minutes(sess.end_time)

        # Institutional hours, breaks, holidays
        start_slot = slot_lookup.get((sess.day_of_week, sess.start_time))
        if sess.day_of_week not in working_days or start_slot is None:
            counts["institutional_hour_violations"] += 1
            violations.append(
                {
                    "type": "institutional_hours",
                    "message": f"Session on {sess.day_of_week} {sess.start_time}-{sess.end_time} is outside working hours or on a holiday/break.",
                    "session_ids": [sess.id],
                }
            )
        else:
            group = find_consecutive_slot_group(slots, start_slot.slot_id, sess.slot_span)
            if not group or group[-1].end_min != e_min:
                counts["lab_continuity_violations"] += 1
                violations.append(
                    {
                        "type": "consecutive_slots",
                        "message": f"Session on {sess.day_of_week} {sess.start_time}-{sess.end_time} is not a valid consecutive slot block (or crosses break).",
                        "session_ids": [sess.id],
                    }
                )

        if room:
            if room.operational_status != "active":
                counts["inactive_room_violations"] += 1
                violations.append(
                    {
                        "type": "inactive_room",
                        "message": f"Room '{room.name}' has operational status '{room.operational_status}' and cannot be scheduled.",
                        "session_ids": [sess.id],
                    }
                )
            if batch and room.capacity < batch.student_count:
                counts["capacity_violations"] += 1
                violations.append(
                    {
                        "type": "capacity",
                        "message": f"Room '{room.name}' (capacity {room.capacity}) cannot accommodate batch '{batch.name}' ({batch.student_count} students).",
                        "session_ids": [sess.id],
                    }
                )
            if not is_room_available_for_window(room, sess.day_of_week, s_min, e_min):
                counts["availability_violations"] += 1
                violations.append(
                    {
                        "type": "room_availability",
                        "message": f"Room '{room.name}' is unavailable on {sess.day_of_week} {sess.start_time}-{sess.end_time}.",
                        "session_ids": [sess.id],
                    }
                )

        if (sess.faculty_id, sess.subject_id) not in qual_pairs:
            counts["qualification_violations"] += 1
            violations.append(
                {
                    "type": "qualification",
                    "message": f"Faculty '{fac.name if fac else sess.faculty_id}' is not qualified for subject '{subj.code if subj else sess.subject_id}'.",
                    "session_ids": [sess.id],
                }
            )

        if fac:
            if not is_faculty_available_for_window(fac, sess.day_of_week, s_min, e_min):
                counts["availability_violations"] += 1
                violations.append(
                    {
                        "type": "faculty_availability",
                        "message": f"Faculty '{fac.name}' is unavailable on {sess.day_of_week} {sess.start_time}-{sess.end_time}.",
                        "session_ids": [sess.id],
                    }
                )
            faculty_weekly_minutes[fac.id] += sess.duration_minutes

        scheduled_counts[(sess.batch_id, sess.subject_id, sess.session_type)] += 1

    # Workload check
    for fid, total_min in faculty_weekly_minutes.items():
        fac = faculty_map.get(fid)
        if fac and total_min > fac.max_weekly_workload * 60:
            counts["workload_violations"] += 1
            violations.append(
                {
                    "type": "workload",
                    "message": f"Faculty '{fac.name}' workload ({total_min / 60:.1f}h) exceeds maximum ({fac.max_weekly_workload}h).",
                    "session_ids": [],
                }
            )

    # Weekly requirement coverage check
    requirements, _, _, _, _, _ = generate_session_requirements(
        db,
        config,
        academic_year_id=timetable.academic_year_id,
        semester_id=timetable.semester_id,
        department_id=timetable.department_id,
    )
    required_counts: Dict[Tuple[int, int, str], int] = defaultdict(int)
    for req in requirements:
        required_counts[(req.batch.id, req.subject.id, req.session_type)] += 1

    for key, req_cnt in required_counts.items():
        got_cnt = scheduled_counts.get(key, 0)
        if got_cnt != req_cnt:
            counts["requirement_violations"] += 1
            bt = batches.get(key[0])
            sb = subjects.get(key[1])
            violations.append(
                {
                    "type": "weekly_requirement",
                    "message": f"Batch '{bt.name if bt else key[0]}' subject '{sb.code if sb else key[1]}' ({key[2]}): required {req_cnt} session(s), found {got_cnt}.",
                    "session_ids": [],
                }
            )

    total_violations = sum(counts.values())
    return {
        "is_valid": total_violations == 0,
        "hard_constraint_violations": total_violations,
        **counts,
        "violations": violations,
    }

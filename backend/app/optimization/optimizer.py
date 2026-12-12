from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models import Faculty, Room, SchedulingJob, Timetable, TimetableSession
from app.scheduling.cpsat_solver import solve_timetable_cpsat
from app.scheduling.requirements import generate_session_requirements
from app.scheduling.validator import compute_quality_metrics, validate_timetable_independently
from app.schemas.scheduling import OptimizationRequest
from app.services.audit_service import get_or_create_active_config, record_audit_log
from app.services.scheduling_service import create_version_snapshot


def run_soft_optimization(db: Session, payload: OptimizationRequest) -> Dict[str, Any]:
    """
    Optimize an existing valid timetable across soft constraints (idle gaps, faculty fatigue,
    workload balance, room changes, weekly spread) while strictly preserving all hard constraints.
    """
    timetable = db.get(Timetable, payload.timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", payload.timetable_id)

    config = get_or_create_active_config(db)
    existing_sessions = (
        db.query(TimetableSession)
        .filter(TimetableSession.timetable_id == timetable.id, TimetableSession.status != "cancelled")
        .all()
    )
    baseline_validation = validate_timetable_independently(
        db, timetable, config, sessions_override=existing_sessions
    )
    if not baseline_validation["is_valid"]:
        raise ValidationDomainError(
            "Baseline timetable has hard-constraint violations and cannot be soft-optimized until resolved.",
            details=baseline_validation,
        )

    faculty_list = db.query(Faculty).all()
    fac_map = {f.id: f for f in faculty_list}
    rooms = db.query(Room).all()
    before_metrics = compute_quality_metrics(existing_sessions, config, fac_map, rooms)

    job = SchedulingJob(
        timetable_id=timetable.id,
        job_type="optimize",
        status="running",
        progress_percent=20,
        message="Running CP-SAT soft-constraint optimization...",
        parameters=payload.model_dump(),
        started_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.flush()

    requirements, _, _, active_faculty, active_rooms, _ = generate_session_requirements(
        db,
        config,
        academic_year_id=timetable.academic_year_id,
        semester_id=timetable.semester_id,
        department_id=timetable.department_id,
    )

    weights = dict(config.solver_weights or {})
    if payload.weights:
        weights.update(payload.weights)

    solve_result = solve_timetable_cpsat(
        requirements=requirements,
        faculty_list=active_faculty,
        rooms=active_rooms,
        config=config,
        time_limit_seconds=payload.time_limit_seconds,
        soft_weights_override=weights,
        warm_start_sessions=existing_sessions,
    )

    if solve_result.solver_status not in ("OPTIMAL", "FEASIBLE"):
        job.status = "failed"
        job.solver_status = solve_result.solver_status
        job.progress_percent = 100
        job.completed_at = datetime.now(timezone.utc)
        job.message = f"Optimization ended with status {solve_result.solver_status}."
        job.result_summary = {
            "timetable_id": timetable.id,
            "before": before_metrics,
            "after": before_metrics,
            "quality_delta": 0.0,
            "validation": baseline_validation,
            "applied": False,
        }
        db.commit()
        db.refresh(job)
        return job.result_summary | {"job_id": job.id, "solver_status": solve_result.solver_status}

    candidate_sessions: List[TimetableSession] = []
    for asgn in solve_result.assignments:
        candidate_sessions.append(
            TimetableSession(
                timetable_id=timetable.id,
                batch_id=asgn.requirement.batch.id,
                subject_id=asgn.requirement.subject.id,
                faculty_id=asgn.faculty.id,
                room_id=asgn.room.id,
                day_of_week=asgn.start_slot.day_of_week,
                start_time=asgn.start_slot.start_time,
                end_time=asgn.end_slot.end_time,
                duration_minutes=asgn.requirement.duration_minutes,
                session_type=asgn.requirement.session_type,
                slot_index=asgn.start_slot.slot_index,
                slot_span=asgn.requirement.slot_span,
                status="scheduled",
            )
        )

    after_validation = validate_timetable_independently(
        db, timetable, config, sessions_override=candidate_sessions
    )
    if not after_validation["is_valid"]:
        job.status = "failed"
        job.solver_status = solve_result.solver_status
        job.progress_percent = 100
        job.completed_at = datetime.now(timezone.utc)
        job.message = "Optimized candidate failed independent hard-constraint validation; original schedule preserved."
        job.result_summary = {
            "timetable_id": timetable.id,
            "before": before_metrics,
            "after": before_metrics,
            "validation": after_validation,
            "applied": False,
        }
        db.commit()
        db.refresh(job)
        return job.result_summary | {"job_id": job.id, "solver_status": solve_result.solver_status}

    after_metrics = compute_quality_metrics(candidate_sessions, config, fac_map, active_rooms)
    improved = after_metrics["quality_score"] >= before_metrics["quality_score"]
    applied = False

    if payload.apply_immediately and improved:
        db.query(TimetableSession).filter(TimetableSession.timetable_id == timetable.id).delete()
        for cs in candidate_sessions:
            db.add(cs)
        timetable.quality_score = after_metrics["quality_score"]
        timetable.soft_penalty = after_metrics["soft_penalty"]
        timetable.validation_summary = {**after_validation, **after_metrics}
        timetable.solver_status = solve_result.solver_status
        timetable.version += 1
        applied = True

        create_version_snapshot(
            db,
            timetable,
            action="optimized",
            summary=f"Soft-optimized timetable: quality {before_metrics['quality_score']} -> {after_metrics['quality_score']}",
        )
        record_audit_log(
            db,
            "timetable",
            timetable.id,
            "optimize",
            f"Optimized timetable '{timetable.name}': quality {before_metrics['quality_score']} -> {after_metrics['quality_score']}",
        )

    result_payload = {
        "job_id": job.id,
        "timetable_id": timetable.id,
        "solver_status": solve_result.solver_status,
        "generation_time_ms": solve_result.generation_time_ms,
        "before": before_metrics,
        "after": after_metrics,
        "quality_delta": round(after_metrics["quality_score"] - before_metrics["quality_score"], 2),
        "validation": after_validation,
        "applied": applied,
    }

    job.status = "completed"
    job.solver_status = solve_result.solver_status
    job.progress_percent = 100
    job.completed_at = datetime.now(timezone.utc)
    job.message = (
        f"Optimization complete ({solve_result.solver_status}). "
        f"Quality: {before_metrics['quality_score']} -> {after_metrics['quality_score']}."
    )
    job.result_summary = result_payload

    db.commit()
    db.refresh(job)
    return result_payload

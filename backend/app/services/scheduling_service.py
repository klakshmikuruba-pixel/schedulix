from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models import (
    AcademicYear,
    Batch,
    ConflictReport,
    Department,
    Faculty,
    FacultyRequest,
    InstitutionalConfiguration,
    ReschedulingRecommendation,
    Room,
    SchedulingJob,
    Semester,
    Timetable,
    TimetableSession,
    TimetableVersion,
    UnavailabilityReport,
)
from app.scheduling.cpsat_solver import solve_timetable_cpsat
from app.scheduling.requirements import generate_session_requirements
from app.scheduling.validator import compute_quality_metrics, validate_timetable_independently
from app.schemas.common import DeleteResponse
from app.schemas.scheduling import (
    TimetableDetailRead,
    TimetableGenerateRequest,
    TimetableRead,
    TimetableSessionRead,
)
from app.services.audit_service import get_or_create_active_config, record_audit_log


def serialize_session(s: TimetableSession) -> TimetableSessionRead:
    return TimetableSessionRead(
        id=s.id,
        timetable_id=s.timetable_id,
        batch_id=s.batch_id,
        batch_name=s.batch.name if s.batch else None,
        subject_id=s.subject_id,
        subject_code=s.subject.code if s.subject else None,
        subject_name=s.subject.name if s.subject else None,
        faculty_id=s.faculty_id,
        faculty_name=s.faculty.name if s.faculty else None,
        room_id=s.room_id,
        room_name=s.room.name if s.room else None,
        room_building=s.room.building if s.room else None,
        room_type=s.room.room_type if s.room else None,
        department_id=s.batch.department_id if s.batch else None,
        department_name=s.batch.department.name if s.batch and s.batch.department else None,
        day_of_week=s.day_of_week,
        start_time=s.start_time,
        end_time=s.end_time,
        duration_minutes=s.duration_minutes,
        session_type=s.session_type,
        slot_index=s.slot_index,
        slot_span=s.slot_span,
        is_locked=s.is_locked,
        status=s.status,
        notes=s.notes,
    )


def create_version_snapshot(
    db: Session, timetable: Timetable, action: str, summary: str
) -> TimetableVersion:
    """Save an immutable snapshot of the timetable's current sessions."""
    sessions = (
        db.query(TimetableSession)
        .filter(TimetableSession.timetable_id == timetable.id)
        .order_by(TimetableSession.id.asc())
        .all()
    )
    snapshot = {
        "status": timetable.status,
        "quality_score": timetable.quality_score,
        "soft_penalty": timetable.soft_penalty,
        "sessions": [
            {
                "id": s.id,
                "batch_id": s.batch_id,
                "subject_id": s.subject_id,
                "faculty_id": s.faculty_id,
                "room_id": s.room_id,
                "day_of_week": s.day_of_week,
                "start_time": s.start_time,
                "end_time": s.end_time,
                "session_type": s.session_type,
                "status": s.status,
            }
            for s in sessions
        ],
    }
    version = TimetableVersion(
        timetable_id=timetable.id,
        version_number=timetable.version,
        action=action,
        summary=summary,
        snapshot=snapshot,
    )
    db.add(version)
    return version


def generate_timetable(db: Session, payload: TimetableGenerateRequest) -> Dict[str, Any]:
    """Run full CP-SAT generation, independent validation, and persistence."""
    config = get_or_create_active_config(db)
    academic_year_id = payload.academic_year_id or config.academic_year_id
    semester_id = payload.semester_id or config.semester_id
    if payload.semester_id is None:
        has_batches = (
            db.query(Batch.id)
            .filter(
                Batch.status == "active",
                Batch.academic_year_id == academic_year_id,
                Batch.semester_id == semester_id,
            )
            .first()
        )
        if not has_batches:
            fallback_batch = (
                db.query(Batch)
                .filter(Batch.status == "active", Batch.academic_year_id == academic_year_id)
                .order_by(Batch.id.asc())
                .first()
            )
            if fallback_batch:
                semester_id = fallback_batch.semester_id

    job = SchedulingJob(
        job_type="generate",
        status="running",
        progress_percent=15,
        message="Loading institutional data and generating session requirements...",
        parameters=payload.model_dump(),
        started_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.flush()

    requirements, _, _, faculty_list, rooms, req_diagnostics = generate_session_requirements(
        db,
        config,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=payload.department_id,
    )

    job.progress_percent = 45
    job.message = f"Solving CP-SAT model for {len(requirements)} session requirements..."
    db.flush()

    solve_result = solve_timetable_cpsat(
        requirements=requirements,
        faculty_list=faculty_list,
        rooms=rooms,
        config=config,
        time_limit_seconds=payload.time_limit_seconds,
    )

    all_diagnostics = req_diagnostics + solve_result.diagnostics
    latest_version = (
        db.query(Timetable)
        .filter(Timetable.name == payload.name.strip())
        .order_by(Timetable.version.desc())
        .first()
    )
    next_version = (latest_version.version + 1) if latest_version else 1

    timetable = Timetable(
        name=payload.name.strip(),
        version=next_version,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=payload.department_id,
        status="draft",
        solver_status=solve_result.solver_status,
        generation_time_ms=solve_result.generation_time_ms,
        quality_score=0.0,
        soft_penalty=0.0,
        required_sessions_count=len(requirements),
        scheduled_sessions_count=len(solve_result.assignments),
        unscheduled_sessions_count=max(0, len(requirements) - len(solve_result.assignments)),
        validation_summary={},
        diagnostics=all_diagnostics,
        created_by="admin",
    )
    db.add(timetable)
    db.flush()

    created_sessions: List[TimetableSession] = []
    for asgn in solve_result.assignments:
        sess = TimetableSession(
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
        db.add(sess)
        created_sessions.append(sess)
    db.flush()

    if solve_result.solver_status in ("OPTIMAL", "FEASIBLE"):
        validation = validate_timetable_independently(
            db, timetable, config, sessions_override=created_sessions
        )
        fac_map = {f.id: f for f in faculty_list}
        metrics = compute_quality_metrics(created_sessions, config, fac_map, rooms)

        timetable.validation_summary = {**validation, **metrics}
        timetable.quality_score = metrics["quality_score"]
        timetable.soft_penalty = metrics["soft_penalty"]
        if validation["is_valid"]:
            timetable.status = "validated"
        else:
            timetable.status = "draft"
            all_diagnostics.append(
                f"Independent validator rejected schedule with {validation['hard_constraint_violations']} hard constraint violation(s)."
            )
            timetable.diagnostics = all_diagnostics

        job.status = "completed"
        job.solver_status = solve_result.solver_status
        job.progress_percent = 100
        job.message = (
            f"Generated {len(created_sessions)}/{len(requirements)} sessions "
            f"({solve_result.solver_status}) in {solve_result.generation_time_ms}ms."
        )
    else:
        validation = {
            "is_valid": False,
            "hard_constraint_violations": len(requirements),
            "faculty_conflicts": 0,
            "room_conflicts": 0,
            "batch_conflicts": 0,
            "capacity_violations": 0,
            "qualification_violations": 0,
            "availability_violations": 0,
            "workload_violations": 0,
            "requirement_violations": len(requirements),
            "lab_continuity_violations": 0,
            "institutional_hour_violations": 0,
            "inactive_room_violations": 0,
            "violations": [{"type": "infeasible", "message": d} for d in all_diagnostics],
        }
        timetable.validation_summary = validation
        job.status = "failed"
        job.solver_status = solve_result.solver_status
        job.progress_percent = 100
        job.message = f"Scheduling failed with status {solve_result.solver_status}."

    job.timetable_id = timetable.id
    job.completed_at = datetime.now(timezone.utc)
    job.result_summary = {
        "timetable_id": timetable.id,
        "solver_status": solve_result.solver_status,
        "required_sessions": timetable.required_sessions_count,
        "scheduled_sessions": timetable.scheduled_sessions_count,
        "unscheduled_sessions": timetable.unscheduled_sessions_count,
        "quality_score": timetable.quality_score,
        "validation_passed": timetable.validation_summary.get("is_valid", False),
    }

    create_version_snapshot(
        db,
        timetable,
        action="created",
        summary=f"Generated timetable v{timetable.version} ({solve_result.solver_status})",
    )
    record_audit_log(
        db,
        entity_type="timetable",
        entity_id=timetable.id,
        action="generate",
        summary=f"Generated timetable '{timetable.name}' v{timetable.version}: {solve_result.solver_status} ({timetable.scheduled_sessions_count}/{timetable.required_sessions_count} sessions)",
        details=job.result_summary,
    )
    db.commit()
    db.refresh(timetable)
    db.refresh(job)

    return {"job": job, "timetable": timetable}


def get_timetable_detail(db: Session, timetable_id: int) -> TimetableDetailRead:
    timetable = db.get(Timetable, timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", timetable_id)

    sessions = (
        db.query(TimetableSession)
        .options(
            joinedload(TimetableSession.batch).joinedload(
                # type: ignore[arg-type]
                __import__("app.models", fromlist=["Batch"]).Batch.department
            ),
            joinedload(TimetableSession.subject),
            joinedload(TimetableSession.faculty),
            joinedload(TimetableSession.room),
        )
        .filter(TimetableSession.timetable_id == timetable_id)
        .order_by(TimetableSession.day_of_week.asc(), TimetableSession.start_time.asc())
        .all()
    )

    base = serialize_timetables(db, [timetable])[0]
    return TimetableDetailRead(**base.model_dump(), sessions=[serialize_session(s) for s in sessions])


def serialize_timetables(db: Session, timetables: List[Timetable]) -> List[TimetableRead]:
    """Attach academic year, semester, department, and batch labels to TimetableRead payloads."""
    if not timetables:
        return []

    year_ids = {t.academic_year_id for t in timetables if t.academic_year_id is not None}
    sem_ids = {t.semester_id for t in timetables if t.semester_id is not None}
    dept_ids = {t.department_id for t in timetables if t.department_id is not None}
    tt_ids = [t.id for t in timetables]

    years_map = (
        {y.id: y.name for y in db.query(AcademicYear).filter(AcademicYear.id.in_(year_ids)).all()}
        if year_ids
        else {}
    )
    sems_map = (
        {s.id: s for s in db.query(Semester).filter(Semester.id.in_(sem_ids)).all()}
        if sem_ids
        else {}
    )
    depts_map = (
        {d.id: d for d in db.query(Department).filter(Department.id.in_(dept_ids)).all()}
        if dept_ids
        else {}
    )

    batches_by_tt: Dict[int, List[str]] = {}
    session_batch_rows = (
        db.query(TimetableSession.timetable_id, Batch.name)
        .join(Batch, TimetableSession.batch_id == Batch.id)
        .filter(TimetableSession.timetable_id.in_(tt_ids))
        .distinct()
        .order_by(Batch.name.asc())
        .all()
    )
    for tt_id, batch_name in session_batch_rows:
        batches_by_tt.setdefault(tt_id, []).append(batch_name)

    result: List[TimetableRead] = []
    for t in timetables:
        base = TimetableRead.model_validate(t)
        sem = sems_map.get(t.semester_id) if t.semester_id is not None else None
        dept = depts_map.get(t.department_id) if t.department_id is not None else None
        result.append(
            base.model_copy(
                update={
                    "academic_year_name": years_map.get(t.academic_year_id)
                    if t.academic_year_id is not None
                    else None,
                    "semester_name": sem.name if sem else None,
                    "semester_number": sem.semester_number if sem else None,
                    "department_name": dept.name if dept else None,
                    "department_code": dept.code if dept else None,
                    "batch_names": batches_by_tt.get(t.id, []),
                }
            )
        )
    return result


def delete_timetable(db: Session, timetable_id: int, actor_email: str) -> DeleteResponse:
    """Safely delete a timetable and its owned sessions/versions while preserving audit and request history."""
    timetable = db.get(Timetable, timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", timetable_id)

    enriched = serialize_timetables(db, [timetable])[0]
    session_ids = [
        row[0]
        for row in db.query(TimetableSession.id)
        .filter(TimetableSession.timetable_id == timetable_id)
        .all()
    ]
    version_count = (
        db.query(TimetableVersion.id)
        .filter(TimetableVersion.timetable_id == timetable_id)
        .count()
    )

    # Preserve FacultyRequest & SchedulingJob history while clearing foreign-key pointers
    if session_ids:
        db.query(FacultyRequest).filter(FacultyRequest.session_id.in_(session_ids)).update(
            {FacultyRequest.session_id: None}, synchronize_session=False
        )
    db.query(FacultyRequest).filter(FacultyRequest.timetable_id == timetable_id).update(
        {FacultyRequest.timetable_id: None}, synchronize_session=False
    )
    db.query(SchedulingJob).filter(SchedulingJob.timetable_id == timetable_id).update(
        {SchedulingJob.timetable_id: None}, synchronize_session=False
    )

    # Delete owned conflict, unavailability, version, and session records cleanly
    db.query(ReschedulingRecommendation).filter(
        ReschedulingRecommendation.timetable_id == timetable_id
    ).delete(synchronize_session=False)
    db.query(ConflictReport).filter(ConflictReport.timetable_id == timetable_id).delete(
        synchronize_session=False
    )
    db.query(UnavailabilityReport).filter(
        UnavailabilityReport.timetable_id == timetable_id
    ).delete(synchronize_session=False)
    db.query(TimetableVersion).filter(TimetableVersion.timetable_id == timetable_id).delete(
        synchronize_session=False
    )
    db.query(TimetableSession).filter(TimetableSession.timetable_id == timetable_id).delete(
        synchronize_session=False
    )

    tt_name = timetable.name
    tt_version = timetable.version
    tt_status = timetable.status
    db.delete(timetable)

    record_audit_log(
        db,
        entity_type="timetable",
        entity_id=timetable_id,
        action="delete",
        actor=actor_email,
        summary=f"Deleted timetable '{tt_name}' v{tt_version} ({tt_status}) with {len(session_ids)} session(s)",
        details={
            "timetable_id": timetable_id,
            "name": tt_name,
            "version": tt_version,
            "status": tt_status,
            "academic_year": enriched.academic_year_name,
            "semester": enriched.semester_name,
            "department": enriched.department_name or "All Active Departments",
            "batches": enriched.batch_names,
            "deleted_sessions": len(session_ids),
            "deleted_versions": version_count,
            "deleted_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    db.commit()
    return DeleteResponse(
        deleted=True,
        id=timetable_id,
        message=f"Timetable '{tt_name}' (v{tt_version}) has been deleted.",
    )


def validate_existing_timetable(db: Session, timetable_id: int) -> Dict[str, Any]:
    timetable = db.get(Timetable, timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", timetable_id)
    config = get_or_create_active_config(db)
    validation = validate_timetable_independently(db, timetable, config)

    sessions = (
        db.query(TimetableSession)
        .filter(TimetableSession.timetable_id == timetable_id, TimetableSession.status != "cancelled")
        .all()
    )
    fac_map = {f.id: f for f in db.query(Faculty).all()}
    rooms = db.query(Room).all()
    metrics = compute_quality_metrics(sessions, config, fac_map, rooms)

    timetable.validation_summary = {**validation, **metrics}
    timetable.quality_score = metrics["quality_score"]
    timetable.soft_penalty = metrics["soft_penalty"]
    if validation["is_valid"] and timetable.status == "draft":
        timetable.status = "validated"
    elif not validation["is_valid"]:
        timetable.status = "draft"

    record_audit_log(
        db,
        "timetable",
        timetable.id,
        "validate",
        f"Validated timetable '{timetable.name}': valid={validation['is_valid']}",
    )
    db.commit()
    return validation


def publish_timetable(db: Session, timetable_id: int) -> Timetable:
    timetable = db.get(Timetable, timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", timetable_id)

    config = get_or_create_active_config(db)
    validation = validate_timetable_independently(db, timetable, config)
    if not validation["is_valid"]:
        raise ValidationDomainError(
            f"Only timetables that pass independent validation may be published. Found {validation['hard_constraint_violations']} violation(s).",
            details=validation,
        )

    # Archive previously published timetables in the same scope while preserving their history
    prev_query = db.query(Timetable).filter(
        Timetable.status == "published",
        Timetable.id != timetable_id,
    )
    if timetable.academic_year_id is not None:
        prev_query = prev_query.filter(Timetable.academic_year_id == timetable.academic_year_id)
    if timetable.semester_id is not None:
        prev_query = prev_query.filter(Timetable.semester_id == timetable.semester_id)
    for prev in prev_query.all():
        prev.status = "archived"
        create_version_snapshot(db, prev, "archived", f"Archived when timetable #{timetable_id} published")

    timetable.status = "published"
    timetable.published_at = datetime.now(timezone.utc)
    timetable.version += 1
    create_version_snapshot(db, timetable, "published", f"Published timetable '{timetable.name}' v{timetable.version}")
    record_audit_log(
        db,
        "timetable",
        timetable.id,
        "publish",
        f"Published timetable '{timetable.name}' v{timetable.version}",
    )
    db.commit()
    db.refresh(timetable)
    return timetable

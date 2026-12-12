from collections import defaultdict
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.core.auth import require_admin
from app.database.session import get_db
from app.models import (
    AuditLog,
    Batch,
    ConflictReport,
    Department,
    Faculty,
    Room,
    Subject,
    Timetable,
    TimetableSession,
)
from app.scheduling.slot_builder import build_time_slots
from app.scheduling.validator import compute_quality_metrics
from app.services.audit_service import get_or_create_active_config

router = APIRouter(
    prefix="/api/analytics",
    tags=["Analytics & Dashboard"],
    dependencies=[Depends(require_admin)],
)


def _pick_analytics_timetable(db: Session, timetable_id: Optional[int] = None) -> Optional[Timetable]:
    if timetable_id is not None:
        return db.get(Timetable, timetable_id)
    for st in ("published", "validated", "draft"):
        tt = db.query(Timetable).filter(Timetable.status == st).order_by(Timetable.id.desc()).first()
        if tt:
            return tt
    return None


@router.get("/overview")
def get_analytics_overview(
    timetable_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    config = get_or_create_active_config(db)
    slots, working_days = build_time_slots(config)

    departments = db.query(Department).all()
    batches = db.query(Batch).options(joinedload(Batch.department)).all()
    subjects = db.query(Subject).all()
    faculty_list = db.query(Faculty).all()
    rooms = db.query(Room).all()

    published_count = db.query(Timetable).filter(Timetable.status == "published").count()
    active_conflicts_count = db.query(ConflictReport).filter(ConflictReport.status == "open").count()
    recent_logs = (
        db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(12).all()
    )

    tt = _pick_analytics_timetable(db, timetable_id)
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
            .filter(TimetableSession.timetable_id == tt.id, TimetableSession.status != "cancelled")
            .all()
        )

    active_fac = [f for f in faculty_list if f.status == "active"]
    active_rooms = [r for r in rooms if r.operational_status == "active"]
    total_fac_capacity_mins = sum(f.max_weekly_workload * 60 for f in active_fac)
    used_fac_mins = sum(s.duration_minutes for s in sessions)
    faculty_util_pct = (
        round((used_fac_mins / total_fac_capacity_mins) * 100.0, 1)
        if total_fac_capacity_mins > 0
        else 0.0
    )

    total_room_capacity_mins = len(active_rooms) * len(slots) * config.slot_duration_minutes
    room_util_pct = (
        round((used_fac_mins / total_room_capacity_mins) * 100.0, 1)
        if total_room_capacity_mins > 0
        else 0.0
    )

    # Department distribution
    dept_sessions: Dict[int, int] = defaultdict(int)
    for s in sessions:
        if s.batch:
            dept_sessions[s.batch.department_id] += 1

    dept_dist = [
        {
            "department_code": d.code,
            "department_name": d.name,
            "batches": sum(1 for b in batches if b.department_id == d.id),
            "subjects": sum(1 for sb in subjects if sb.department_id == d.id),
            "faculty": sum(1 for f in faculty_list if f.department_id == d.id),
            "scheduled_sessions": dept_sessions.get(d.id, 0),
        }
        for d in departments
    ]

    # Daily distribution & Lecture vs Lab
    day_lec: Dict[str, int] = defaultdict(int)
    day_lab: Dict[str, int] = defaultdict(int)
    total_lec = 0
    total_lab = 0
    for s in sessions:
        if s.session_type == "laboratory":
            day_lab[s.day_of_week] += 1
            total_lab += 1
        else:
            day_lec[s.day_of_week] += 1
            total_lec += 1

    daily_dist = [
        {
            "day": d,
            "lectures": day_lec.get(d, 0),
            "laboratories": day_lab.get(d, 0),
            "total": day_lec.get(d, 0) + day_lab.get(d, 0),
        }
        for d in working_days
    ]

    # Student idle-gap analysis per batch
    slot_lookup = {(sl.day_of_week, sl.start_time): sl for sl in slots}
    batch_day_slots: Dict[tuple, set] = defaultdict(set)
    batch_mins: Dict[int, int] = defaultdict(int)
    for s in sessions:
        batch_mins[s.batch_id] += s.duration_minutes
        sl = slot_lookup.get((s.day_of_week, s.start_time))
        if sl:
            for off in range(s.slot_span):
                batch_day_slots[(s.batch_id, s.day_of_week)].add(sl.slot_index + off)

    idle_gap_analysis = []
    for b in batches:
        gaps = 0
        for d in working_days:
            idx_set = batch_day_slots.get((b.id, d), set())
            if len(idx_set) >= 2:
                for k in range(min(idx_set) + 1, max(idx_set)):
                    if k not in idx_set:
                        gaps += 1
        idle_gap_analysis.append(
            {
                "batch": b.name,
                "idle_gaps": gaps,
                "scheduled_hours": round(batch_mins.get(b.id, 0) / 60.0, 1),
            }
        )

    return {
        "counts": {
            "departments": len(departments),
            "batches": len(batches),
            "subjects": len(subjects),
            "faculty": len(faculty_list),
            "rooms": len(rooms),
            "required_sessions": tt.required_sessions_count if tt else 0,
            "scheduled_sessions": tt.scheduled_sessions_count if tt else 0,
            "unscheduled_sessions": tt.unscheduled_sessions_count if tt else 0,
            "published_timetables": published_count,
            "active_conflicts": active_conflicts_count,
            "faculty_utilization_pct": faculty_util_pct,
            "room_utilization_pct": room_util_pct,
        },
        "active_timetable": (
            {
                "id": tt.id,
                "name": tt.name,
                "version": tt.version,
                "status": tt.status,
                "solver_status": tt.solver_status,
                "quality_score": tt.quality_score,
            }
            if tt
            else None
        ),
        "charts": {
            "department_distribution": dept_dist,
            "daily_distribution": daily_dist,
            "session_type_distribution": [
                {"name": "Lectures", "value": total_lec},
                {"name": "Laboratories", "value": total_lab},
            ],
            "idle_gap_analysis": idle_gap_analysis,
        },
        "recent_activity": [
            {
                "id": log.id,
                "entity_type": log.entity_type,
                "action": log.action,
                "summary": log.summary,
                "actor": log.actor,
                "created_at": log.created_at,
            }
            for log in recent_logs
        ],
    }


@router.get("/faculty-utilization")
def get_faculty_utilization(
    timetable_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    tt = _pick_analytics_timetable(db, timetable_id)
    faculty_list = db.query(Faculty).options(joinedload(Faculty.department)).order_by(Faculty.name.asc()).all()
    sessions = (
        db.query(TimetableSession)
        .filter(TimetableSession.timetable_id == tt.id, TimetableSession.status != "cancelled")
        .all()
        if tt
        else []
    )
    mins_by_fac: Dict[int, int] = defaultdict(int)
    cnt_by_fac: Dict[int, int] = defaultdict(int)
    for s in sessions:
        mins_by_fac[s.faculty_id] += s.duration_minutes
        cnt_by_fac[s.faculty_id] += 1

    return [
        {
            "faculty_id": f.id,
            "name": f.name,
            "department": f.department.code if f.department else "",
            "assigned_hours": round(mins_by_fac.get(f.id, 0) / 60.0, 1),
            "max_weekly_workload": f.max_weekly_workload,
            "utilization_pct": round(
                (mins_by_fac.get(f.id, 0) / max(1, f.max_weekly_workload * 60)) * 100.0, 1
            ),
            "session_count": cnt_by_fac.get(f.id, 0),
        }
        for f in faculty_list
    ]


@router.get("/room-utilization")
def get_room_utilization(
    timetable_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    config = get_or_create_active_config(db)
    slots, _ = build_time_slots(config)
    available_hours = round((len(slots) * config.slot_duration_minutes) / 60.0, 1)

    tt = _pick_analytics_timetable(db, timetable_id)
    rooms = db.query(Room).order_by(Room.building.asc(), Room.name.asc()).all()
    sessions = (
        db.query(TimetableSession)
        .filter(TimetableSession.timetable_id == tt.id, TimetableSession.status != "cancelled")
        .all()
        if tt
        else []
    )
    mins_by_room: Dict[int, int] = defaultdict(int)
    cnt_by_room: Dict[int, int] = defaultdict(int)
    for s in sessions:
        mins_by_room[s.room_id] += s.duration_minutes
        cnt_by_room[s.room_id] += 1

    return [
        {
            "room_id": r.id,
            "name": r.name,
            "building": r.building,
            "room_type": r.room_type,
            "capacity": r.capacity,
            "operational_status": r.operational_status,
            "assigned_hours": round(mins_by_room.get(r.id, 0) / 60.0, 1),
            "available_hours": available_hours,
            "utilization_pct": round(
                ((mins_by_room.get(r.id, 0) / 60.0) / max(1.0, available_hours)) * 100.0, 1
            ),
            "session_count": cnt_by_room.get(r.id, 0),
        }
        for r in rooms
    ]


@router.get("/scheduling-quality")
def get_scheduling_quality(
    timetable_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    config = get_or_create_active_config(db)
    tt = _pick_analytics_timetable(db, timetable_id)
    timetables = db.query(Timetable).order_by(Timetable.id.asc()).all()
    history = [
        {
            "id": t.id,
            "name": f"{t.name} v{t.version}",
            "status": t.status,
            "solver_status": t.solver_status,
            "quality_score": t.quality_score,
            "soft_penalty": t.soft_penalty,
        }
        for t in timetables
    ]

    if not tt:
        return {"active_metrics": None, "history": history}

    sessions = (
        db.query(TimetableSession)
        .filter(TimetableSession.timetable_id == tt.id, TimetableSession.status != "cancelled")
        .all()
    )
    fac_map = {f.id: f for f in db.query(Faculty).all()}
    rooms = db.query(Room).all()
    metrics = compute_quality_metrics(sessions, config, fac_map, rooms)

    return {
        "timetable_id": tt.id,
        "timetable_name": tt.name,
        "active_metrics": metrics,
        "history": history,
    }

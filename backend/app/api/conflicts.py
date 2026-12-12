from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, joinedload

from app.conflict_resolution.engine import (
    approve_recommendation,
    generate_recommendations_for_conflict,
    reject_recommendation,
    report_faculty_unavailability,
    report_room_outage,
)
from app.core.auth import require_admin
from app.core.exceptions import NotFoundError
from app.database.session import get_db
from app.models import Batch, ConflictReport, Faculty, Room, Subject, TimetableSession
from app.schemas.conflicts import (
    ConflictReportRead,
    FacultyUnavailabilityRequest,
    ReschedulingRecommendationRead,
    RoomOutageRequest,
)

router = APIRouter(
    prefix="/api/conflicts",
    tags=["Conflict Resolution"],
    dependencies=[Depends(require_admin)],
)


def _enrich_conflict_read(db: Session, c: ConflictReport) -> ConflictReportRead:
    affected_ids = c.affected_session_ids or []
    affected_details = []
    if affected_ids:
        sessions = (
            db.query(TimetableSession)
            .options(
                joinedload(TimetableSession.batch),
                joinedload(TimetableSession.subject),
                joinedload(TimetableSession.faculty),
                joinedload(TimetableSession.room),
            )
            .filter(TimetableSession.id.in_(affected_ids))
            .all()
        )
        for s in sessions:
            affected_details.append(
                {
                    "session_id": s.id,
                    "batch_name": s.batch.name if s.batch else str(s.batch_id),
                    "subject_code": s.subject.code if s.subject else str(s.subject_id),
                    "subject_name": s.subject.name if s.subject else "",
                    "faculty_name": s.faculty.name if s.faculty else str(s.faculty_id),
                    "room_name": s.room.name if s.room else str(s.room_id),
                    "day_of_week": s.day_of_week,
                    "start_time": s.start_time,
                    "end_time": s.end_time,
                    "session_type": s.session_type,
                }
            )

    recs = sorted(c.recommendations, key=lambda r: (r.rank, r.disruption_score))
    return ConflictReportRead(
        id=c.id,
        timetable_id=c.timetable_id,
        unavailability_report_id=c.unavailability_report_id,
        conflict_type=c.conflict_type,
        severity=c.severity,
        title=c.title,
        description=c.description,
        affected_session_ids=affected_ids,
        affected_sessions=affected_details,
        status=c.status,
        resolution_notes=c.resolution_notes,
        recommendations=[ReschedulingRecommendationRead.model_validate(r) for r in recs],
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


@router.get("", response_model=List[ConflictReportRead])
def list_conflicts(
    timetable_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> List[ConflictReportRead]:
    query = db.query(ConflictReport).options(joinedload(ConflictReport.recommendations))
    if timetable_id is not None:
        query = query.filter(ConflictReport.timetable_id == timetable_id)
    if status_filter:
        query = query.filter(ConflictReport.status == status_filter)
    rows = query.order_by(ConflictReport.created_at.desc(), ConflictReport.id.desc()).all()
    return [_enrich_conflict_read(db, c) for c in rows]


@router.post("/faculty-unavailability", response_model=ConflictReportRead, status_code=status.HTTP_201_CREATED)
def create_faculty_unavailability(
    payload: FacultyUnavailabilityRequest, db: Session = Depends(get_db)
) -> ConflictReportRead:
    conflict = report_faculty_unavailability(db, payload)
    refreshed = (
        db.query(ConflictReport)
        .options(joinedload(ConflictReport.recommendations))
        .filter(ConflictReport.id == conflict.id)
        .first()
    )
    return _enrich_conflict_read(db, refreshed)  # type: ignore[arg-type]


@router.post("/room-outage", response_model=ConflictReportRead, status_code=status.HTTP_201_CREATED)
def create_room_outage(
    payload: RoomOutageRequest, db: Session = Depends(get_db)
) -> ConflictReportRead:
    conflict = report_room_outage(db, payload)
    refreshed = (
        db.query(ConflictReport)
        .options(joinedload(ConflictReport.recommendations))
        .filter(ConflictReport.id == conflict.id)
        .first()
    )
    return _enrich_conflict_read(db, refreshed)  # type: ignore[arg-type]


@router.post("/{conflict_id}/recommendations", response_model=List[ReschedulingRecommendationRead])
def compute_recommendations(
    conflict_id: int,
    max_recommendations: int = Query(default=5, ge=1, le=10),
    db: Session = Depends(get_db),
) -> list:
    if not db.get(ConflictReport, conflict_id):
        raise NotFoundError("ConflictReport", conflict_id)
    recs = generate_recommendations_for_conflict(db, conflict_id, max_recommendations)
    return [ReschedulingRecommendationRead.model_validate(r) for r in recs]


@router.post("/recommendations/{recommendation_id}/approve")
def approve_conflict_recommendation(
    recommendation_id: int, db: Session = Depends(get_db)
) -> dict:
    return approve_recommendation(db, recommendation_id)


@router.post("/recommendations/{recommendation_id}/reject")
def reject_conflict_recommendation(
    recommendation_id: int, db: Session = Depends(get_db)
) -> dict:
    return reject_recommendation(db, recommendation_id)

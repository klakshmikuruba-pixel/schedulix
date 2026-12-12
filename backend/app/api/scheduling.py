from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.auth import require_admin
from app.core.exceptions import NotFoundError
from app.database.session import get_db
from app.models import SchedulingJob, Timetable, TimetableVersion, User
from app.schemas.common import DeleteResponse
from app.schemas.scheduling import (
    SchedulingJobRead,
    TimetableDetailRead,
    TimetableGenerateRequest,
    TimetableRead,
    TimetableVersionRead,
    ValidationReport,
)
from app.services.scheduling_service import (
    delete_timetable,
    generate_timetable,
    get_timetable_detail,
    publish_timetable,
    serialize_timetables,
    validate_existing_timetable,
)

router = APIRouter(
    prefix="/api/scheduling",
    tags=["Scheduling Engine"],
    dependencies=[Depends(require_admin)],
)


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def trigger_timetable_generation(
    payload: TimetableGenerateRequest, db: Session = Depends(get_db)
) -> dict:
    """Run the CP-SAT solver on current institutional DB records and persist results."""
    result = generate_timetable(db, payload)
    return {
        "job": SchedulingJobRead.model_validate(result["job"]),
        "timetable": serialize_timetables(db, [result["timetable"]])[0],
    }


@router.get("/jobs/{job_id}", response_model=SchedulingJobRead)
def get_scheduling_job(job_id: int, db: Session = Depends(get_db)) -> SchedulingJob:
    job = db.get(SchedulingJob, job_id)
    if not job:
        raise NotFoundError("SchedulingJob", job_id)
    return job


@router.get("/timetables", response_model=List[TimetableRead])
def list_timetables(db: Session = Depends(get_db)) -> List[TimetableRead]:
    rows = db.query(Timetable).order_by(Timetable.created_at.desc(), Timetable.id.desc()).all()
    return serialize_timetables(db, rows)


@router.get("/timetables/{timetable_id}", response_model=TimetableDetailRead)
def get_timetable(timetable_id: int, db: Session = Depends(get_db)) -> TimetableDetailRead:
    return get_timetable_detail(db, timetable_id)


@router.post("/timetables/{timetable_id}/validate", response_model=ValidationReport)
def validate_timetable(timetable_id: int, db: Session = Depends(get_db)) -> dict:
    return validate_existing_timetable(db, timetable_id)


@router.post("/timetables/{timetable_id}/publish", response_model=TimetableRead)
def publish_timetable_endpoint(timetable_id: int, db: Session = Depends(get_db)) -> TimetableRead:
    tt = publish_timetable(db, timetable_id)
    return serialize_timetables(db, [tt])[0]


@router.delete("/timetables/{timetable_id}", response_model=DeleteResponse)
def delete_timetable_endpoint(
    timetable_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DeleteResponse:
    """Permanently delete a generated timetable while preserving audit and request history."""
    return delete_timetable(db, timetable_id, actor_email=current_user.email)


@router.get("/timetables/{timetable_id}/versions", response_model=List[TimetableVersionRead])
def list_timetable_versions(timetable_id: int, db: Session = Depends(get_db)) -> List[TimetableVersion]:
    if not db.get(Timetable, timetable_id):
        raise NotFoundError("Timetable", timetable_id)
    return (
        db.query(TimetableVersion)
        .filter(TimetableVersion.timetable_id == timetable_id)
        .order_by(TimetableVersion.id.desc())
        .all()
    )

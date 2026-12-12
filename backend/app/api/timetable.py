from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auth import require_admin
from app.core.exceptions import NotFoundError
from app.database.session import get_db
from app.models import TimetableSession
from app.schemas.scheduling import TimetableSessionUpdate
from app.services.timetable_edit_service import (
    find_valid_alternatives_for_session,
    get_entity_timetable,
    update_session_with_validation,
)

router = APIRouter(
    prefix="/api/timetable",
    tags=["Timetable Explorer & Editing"],
    dependencies=[Depends(require_admin)],
)


@router.get("/batch/{batch_id}")
def get_batch_timetable(
    batch_id: int,
    timetable_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    return get_entity_timetable(db, "batch", batch_id, timetable_id)


@router.get("/faculty/{faculty_id}")
def get_faculty_timetable(
    faculty_id: int,
    timetable_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    return get_entity_timetable(db, "faculty", faculty_id, timetable_id)


@router.get("/room/{room_id}")
def get_room_timetable(
    room_id: int,
    timetable_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    return get_entity_timetable(db, "room", room_id, timetable_id)


@router.put("/sessions/{session_id}")
def edit_timetable_session(
    session_id: int,
    payload: TimetableSessionUpdate,
    db: Session = Depends(get_db),
) -> dict:
    return update_session_with_validation(db, session_id, payload)


@router.get("/sessions/{session_id}/alternatives")
def get_session_alternatives(
    session_id: int,
    limit: int = Query(default=10, ge=1, le=30),
    db: Session = Depends(get_db),
) -> dict:
    session = db.get(TimetableSession, session_id)
    if not session:
        raise NotFoundError("TimetableSession", session_id)
    return {"session_id": session_id, "alternatives": find_valid_alternatives_for_session(db, session, limit)}

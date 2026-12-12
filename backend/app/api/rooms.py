from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.auth import require_admin
from app.core.exceptions import ConflictError, NotFoundError
from app.database.session import get_db
from app.models import Room, RoomAvailability, TimetableSession
from app.schemas.academic import RoomAvailabilitySchema, RoomCreate, RoomRead, RoomUpdate
from app.schemas.common import DeleteResponse
from app.services.audit_service import record_audit_log
from app.utils.time_utils import normalize_day_name

router = APIRouter(
    prefix="/api/rooms",
    tags=["Rooms"],
    dependencies=[Depends(require_admin)],
)


def _to_room_read(room: Room) -> RoomRead:
    windows = [
        RoomAvailabilitySchema(
            day_of_week=w.day_of_week,
            start_time=w.start_time,
            end_time=w.end_time,
            is_available=w.is_available,
        )
        for w in room.availability_windows
    ]
    return RoomRead(
        id=room.id,
        name=room.name,
        building=room.building,
        room_type=room.room_type,
        capacity=room.capacity,
        equipment=room.equipment or [],
        operational_status=room.operational_status,
        availability_windows=windows,
        created_at=room.created_at,
        updated_at=room.updated_at,
    )


def _sync_room_availability(
    db: Session, room_id: int, windows: List[RoomAvailabilitySchema]
) -> None:
    db.query(RoomAvailability).filter(RoomAvailability.room_id == room_id).delete()
    for w in windows:
        db.add(
            RoomAvailability(
                room_id=room_id,
                day_of_week=normalize_day_name(w.day_of_week),
                start_time=w.start_time,
                end_time=w.end_time,
                is_available=w.is_available,
            )
        )


@router.get("", response_model=List[RoomRead])
def list_rooms(
    room_type: Optional[str] = Query(default=None),
    operational_status: Optional[str] = Query(default=None),
    building: Optional[str] = Query(default=None),
    min_capacity: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[RoomRead]:
    query = db.query(Room).options(joinedload(Room.availability_windows))
    if room_type:
        query = query.filter(Room.room_type == room_type)
    if operational_status:
        query = query.filter(Room.operational_status == operational_status)
    if building:
        query = query.filter(Room.building == building)
    if min_capacity is not None:
        query = query.filter(Room.capacity >= min_capacity)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(or_(Room.name.ilike(pattern), Room.building.ilike(pattern)))
    rows = query.order_by(Room.building.asc(), Room.name.asc()).all()
    return [_to_room_read(r) for r in rows]


@router.get("/{room_id}", response_model=RoomRead)
def get_room(room_id: int, db: Session = Depends(get_db)) -> RoomRead:
    room = (
        db.query(Room)
        .options(joinedload(Room.availability_windows))
        .filter(Room.id == room_id)
        .first()
    )
    if not room:
        raise NotFoundError("Room", room_id)
    return _to_room_read(room)


@router.post("", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
def create_room(payload: RoomCreate, db: Session = Depends(get_db)) -> RoomRead:
    name = payload.name.strip()
    building = payload.building.strip()
    dup = db.query(Room).filter(Room.name == name, Room.building == building).first()
    if dup:
        raise ConflictError(f"Room '{name}' in building '{building}' already exists.")

    room = Room(
        name=name,
        building=building,
        room_type=payload.room_type,
        capacity=payload.capacity,
        equipment=payload.equipment,
        operational_status=payload.operational_status,
    )
    db.add(room)
    db.flush()
    if payload.availability_windows:
        _sync_room_availability(db, room.id, payload.availability_windows)
    record_audit_log(db, "room", room.id, "create", f"Created room {room.name} ({room.room_type})")
    db.commit()
    return get_room(room.id, db)


@router.put("/{room_id}", response_model=RoomRead)
def update_room(room_id: int, payload: RoomUpdate, db: Session = Depends(get_db)) -> RoomRead:
    room = db.get(Room, room_id)
    if not room:
        raise NotFoundError("Room", room_id)

    data = payload.model_dump(exclude_unset=True)
    windows = data.pop("availability_windows", None)

    new_name = data.get("name", room.name).strip()
    new_building = data.get("building", room.building).strip()
    dup = (
        db.query(Room)
        .filter(Room.name == new_name, Room.building == new_building, Room.id != room_id)
        .first()
    )
    if dup:
        raise ConflictError(f"Room '{new_name}' in building '{new_building}' already exists.")

    for k, v in data.items():
        setattr(room, k, v.strip() if isinstance(v, str) else v)

    if windows is not None:
        parsed_windows = [RoomAvailabilitySchema(**w) if isinstance(w, dict) else w for w in windows]
        _sync_room_availability(db, room.id, parsed_windows)

    record_audit_log(db, "room", room.id, "update", f"Updated room {room.name}")
    db.commit()
    return get_room(room_id, db)


@router.delete("/{room_id}", response_model=DeleteResponse)
def delete_room(room_id: int, db: Session = Depends(get_db)) -> DeleteResponse:
    room = db.get(Room, room_id)
    if not room:
        raise NotFoundError("Room", room_id)
    session_count = db.query(TimetableSession).filter(TimetableSession.room_id == room_id).count()
    if session_count:
        raise ConflictError(
            f"Cannot delete room '{room.name}' because it is assigned to {session_count} scheduled session(s)."
        )
    name = room.name
    db.delete(room)
    record_audit_log(db, "room", room_id, "delete", f"Deleted room {name}")
    db.commit()
    return DeleteResponse(deleted=True, id=room_id, message=f"Room '{name}' deleted.")

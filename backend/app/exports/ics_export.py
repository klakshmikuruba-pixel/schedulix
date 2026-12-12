from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError
from app.models import Batch, Faculty, Timetable, TimetableSession
from app.services.audit_service import get_or_create_active_config
from app.utils.time_utils import parse_time_minutes

WEEKDAY_INDEX = {
    "Monday": 0,
    "Tuesday": 1,
    "Wednesday": 2,
    "Thursday": 3,
    "Friday": 4,
    "Saturday": 5,
    "Sunday": 6,
}


def _escape_ics(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _next_occurrence(base_date: date, day_of_week: str) -> date:
    target_idx = WEEKDAY_INDEX.get(day_of_week, 0)
    delta = (target_idx - base_date.weekday()) % 7
    return base_date + timedelta(days=delta)


def generate_timetable_ics(
    db: Session,
    timetable_id: int,
    scope: str = "batch",
    entity_id: Optional[int] = None,
    session_id: Optional[int] = None,
) -> str:
    """Generate RFC 5545 compliant ICS calendar text for batch, faculty, or single session."""
    timetable = db.get(Timetable, timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", timetable_id)

    config = get_or_create_active_config(db)
    tz_name = config.timezone or "Asia/Kolkata"
    try:
        ZoneInfo(tz_name)
    except Exception:
        tz_name = "UTC"

    query = (
        db.query(TimetableSession)
        .options(
            joinedload(TimetableSession.batch),
            joinedload(TimetableSession.subject),
            joinedload(TimetableSession.faculty),
            joinedload(TimetableSession.room),
        )
        .filter(TimetableSession.timetable_id == timetable_id, TimetableSession.status != "cancelled")
    )

    if session_id is not None:
        query = query.filter(TimetableSession.id == session_id)
    elif scope == "batch" and entity_id is not None:
        if not db.get(Batch, entity_id):
            raise NotFoundError("Batch", entity_id)
        query = query.filter(TimetableSession.batch_id == entity_id)
    elif scope == "faculty" and entity_id is not None:
        if not db.get(Faculty, entity_id):
            raise NotFoundError("Faculty", entity_id)
        query = query.filter(TimetableSession.faculty_id == entity_id)

    sessions: List[TimetableSession] = query.order_by(
        TimetableSession.day_of_week.asc(), TimetableSession.start_time.asc()
    ).all()

    base_monday = date.today()
    # Anchor recurring weekly events on the current/upcoming Monday
    base_monday = base_monday - timedelta(days=base_monday.weekday())
    dtstamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Schedulix//Academic Timetable Engine//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_escape_ics(timetable.name)}",
        f"X-WR-TIMEZONE:{tz_name}",
    ]

    for sess in sessions:
        event_date = _next_occurrence(base_monday, sess.day_of_week)
        s_min = parse_time_minutes(sess.start_time)
        e_min = parse_time_minutes(sess.end_time)
        dt_start = f"{event_date.strftime('%Y%m%d')}T{s_min // 60:02d}{s_min % 60:02d}00"
        dt_end = f"{event_date.strftime('%Y%m%d')}T{e_min // 60:02d}{e_min % 60:02d}00"

        subj_code = sess.subject.code if sess.subject else str(sess.subject_id)
        subj_name = sess.subject.name if sess.subject else ""
        fac_name = sess.faculty.name if sess.faculty else str(sess.faculty_id)
        room_name = sess.room.name if sess.room else str(sess.room_id)
        building = sess.room.building if sess.room else ""
        batch_name = sess.batch.name if sess.batch else str(sess.batch_id)

        summary = f"{subj_code} - {subj_name} ({sess.session_type.title()})"
        location = f"{room_name}, {building}".strip(", ")
        description = (
            f"Batch: {batch_name}\\n"
            f"Faculty: {fac_name}\\n"
            f"Room: {location}\\n"
            f"Type: {sess.session_type.title()}"
        )
        uid = f"schedulix-tt{timetable.id}-sess{sess.id}@schedulix.local"

        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{uid}",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART;TZID={tz_name}:{dt_start}",
                f"DTEND;TZID={tz_name}:{dt_end}",
                "RRULE:FREQ=WEEKLY;COUNT=16",
                f"SUMMARY:{_escape_ics(summary)}",
                f"LOCATION:{_escape_ics(location)}",
                f"DESCRIPTION:{description}",
                "END:VEVENT",
            ]
        )

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"

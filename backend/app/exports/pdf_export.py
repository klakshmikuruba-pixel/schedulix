from datetime import datetime, timezone
import io
from typing import Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError
from app.models import (
    AcademicYear,
    Batch,
    Department,
    Faculty,
    Room,
    Semester,
    Timetable,
    TimetableSession,
)
from app.scheduling.slot_builder import build_time_slots
from app.services.audit_service import get_or_create_active_config


def _build_entity_table(
    title: str,
    subtitle: str,
    sessions: List[TimetableSession],
    working_days: List[str],
    time_slots: List[str],
    styles,
) -> List:
    elements = []
    elements.append(Paragraph(title, styles["Heading2"]))
    elements.append(Paragraph(subtitle, styles["Normal"]))
    elements.append(Spacer(1, 4 * mm))

    cell_style = ParagraphStyle(
        "CellText",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
    )

    by_day_time: Dict[tuple, List[TimetableSession]] = {}
    for s in sessions:
        by_day_time.setdefault((s.day_of_week, s.start_time), []).append(s)

    header = ["Time"] + working_days
    rows = [header]

    for slot_label in time_slots:
        start_t = slot_label.split("-")[0]
        row = [Paragraph(f"<b>{slot_label}</b>", cell_style)]
        for day in working_days:
            matched = by_day_time.get((day, start_t), [])
            if not matched:
                # Check if an earlier multi-slot lab covers this slot
                spanning = [
                    s
                    for s in sessions
                    if s.day_of_week == day and s.start_time < start_t < s.end_time
                ]
                if spanning:
                    s = spanning[0]
                    text = f"<i>(cont.) {s.subject.code if s.subject else ''} Lab</i>"
                    row.append(Paragraph(text, cell_style))
                else:
                    row.append(Paragraph("-", cell_style))
            else:
                parts = []
                for s in matched:
                    tag = "LAB" if s.session_type == "laboratory" else "LEC"
                    subj_code = s.subject.code if s.subject else str(s.subject_id)
                    subj_name = s.subject.name if s.subject else ""
                    fac_name = s.faculty.name if s.faculty else str(s.faculty_id)
                    rm_name = s.room.name if s.room else str(s.room_id)
                    bt_name = s.batch.name if s.batch else str(s.batch_id)
                    parts.append(
                        f"<b>{subj_code} [{tag}]</b><br/>{subj_name}<br/>"
                        f"{bt_name} | {fac_name}<br/>Room: {rm_name}"
                    )
                row.append(Paragraph("<br/>---<br/>".join(parts), cell_style))
        rows.append(row)

    col_width = (265 * mm) / max(1, len(header))
    table = Table(rows, colWidths=[26 * mm] + [(239 * mm) / max(1, len(working_days))] * len(working_days))
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#312e81")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(table)
    return elements


def generate_timetable_pdf(
    db: Session,
    timetable_id: int,
    scope: str = "batch",
    entity_id: Optional[int] = None,
) -> bytes:
    """Generate a formatted landscape PDF timetable using ReportLab."""
    timetable = db.get(Timetable, timetable_id)
    if not timetable:
        raise NotFoundError("Timetable", timetable_id)

    config = get_or_create_active_config(db)
    slots, working_days = build_time_slots(config)
    first_day = working_days[0] if working_days else "Monday"
    time_slots = [f"{s.start_time}-{s.end_time}" for s in slots if s.day_of_week == first_day]

    year = db.get(AcademicYear, timetable.academic_year_id) if timetable.academic_year_id else None
    sem = db.get(Semester, timetable.semester_id) if timetable.semester_id else None

    sessions_q = (
        db.query(TimetableSession)
        .options(
            joinedload(TimetableSession.batch).joinedload(Batch.department),
            joinedload(TimetableSession.subject),
            joinedload(TimetableSession.faculty),
            joinedload(TimetableSession.room),
        )
        .filter(TimetableSession.timetable_id == timetable_id, TimetableSession.status != "cancelled")
    )

    if scope == "batch" and entity_id is not None:
        if not db.get(Batch, entity_id):
            raise NotFoundError("Batch", entity_id)
        sessions_q = sessions_q.filter(TimetableSession.batch_id == entity_id)
    elif scope == "faculty" and entity_id is not None:
        if not db.get(Faculty, entity_id):
            raise NotFoundError("Faculty", entity_id)
        sessions_q = sessions_q.filter(TimetableSession.faculty_id == entity_id)
    elif scope == "room" and entity_id is not None:
        if not db.get(Room, entity_id):
            raise NotFoundError("Room", entity_id)
        sessions_q = sessions_q.filter(TimetableSession.room_id == entity_id)
    elif scope == "department" and entity_id is not None:
        if not db.get(Department, entity_id):
            raise NotFoundError("Department", entity_id)

    sessions = sessions_q.all()
    if scope == "department" and entity_id is not None:
        sessions = [s for s in sessions if s.batch and s.batch.department_id == entity_id]

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    story = []

    export_date = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    header_meta = (
        f"<b>{config.institution_name}</b> | Timetable: {timetable.name} (v{timetable.version}, {timetable.status}) | "
        f"Academic Year: {year.name if year else 'N/A'} | Semester: {sem.name if sem else 'N/A'} | "
        f"Exported: {export_date}"
    )
    story.append(Paragraph("Schedulix — Official Academic Timetable", styles["Title"]))
    story.append(Paragraph(header_meta, styles["Normal"]))
    story.append(Spacer(1, 5 * mm))

    if scope == "batch":
        grouped: Dict[str, List[TimetableSession]] = {}
        for s in sessions:
            key = s.batch.name if s.batch else f"Batch {s.batch_id}"
            grouped.setdefault(key, []).append(s)
        for idx, (label, grp_sessions) in enumerate(sorted(grouped.items())):
            if idx > 0:
                story.append(PageBreak())
            story.extend(
                _build_entity_table(
                    f"Batch Timetable: {label}",
                    f"Total Weekly Sessions: {len(grp_sessions)}",
                    grp_sessions,
                    working_days,
                    time_slots,
                    styles,
                )
            )
    elif scope == "faculty":
        grouped = {}
        for s in sessions:
            key = s.faculty.name if s.faculty else f"Faculty {s.faculty_id}"
            grouped.setdefault(key, []).append(s)
        for idx, (label, grp_sessions) in enumerate(sorted(grouped.items())):
            if idx > 0:
                story.append(PageBreak())
            story.extend(
                _build_entity_table(
                    f"Faculty Timetable: {label}",
                    f"Assigned Weekly Sessions: {len(grp_sessions)}",
                    grp_sessions,
                    working_days,
                    time_slots,
                    styles,
                )
            )
    elif scope == "room":
        grouped = {}
        for s in sessions:
            key = f"{s.room.name} ({s.room.building})" if s.room else f"Room {s.room_id}"
            grouped.setdefault(key, []).append(s)
        for idx, (label, grp_sessions) in enumerate(sorted(grouped.items())):
            if idx > 0:
                story.append(PageBreak())
            story.extend(
                _build_entity_table(
                    f"Room Schedule: {label}",
                    f"Allocated Sessions: {len(grp_sessions)}",
                    grp_sessions,
                    working_days,
                    time_slots,
                    styles,
                )
            )
    else:
        dept = db.get(Department, entity_id) if entity_id else None
        grouped = {}
        for s in sessions:
            key = s.batch.name if s.batch else f"Batch {s.batch_id}"
            grouped.setdefault(key, []).append(s)
        for idx, (label, grp_sessions) in enumerate(sorted(grouped.items())):
            if idx > 0:
                story.append(PageBreak())
            dept_label = f"{dept.name} ({dept.code}) — " if dept else ""
            story.extend(
                _build_entity_table(
                    f"{dept_label}Batch: {label}",
                    f"Total Sessions: {len(grp_sessions)}",
                    grp_sessions,
                    working_days,
                    time_slots,
                    styles,
                )
            )

    if not sessions:
        story.append(Paragraph("No scheduled sessions match the requested export filter.", styles["Normal"]))

    doc.build(story)
    return buffer.getvalue()

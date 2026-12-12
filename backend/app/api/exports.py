from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.exports.ics_export import generate_timetable_ics
from app.exports.pdf_export import generate_timetable_pdf

router = APIRouter(prefix="/api/export", tags=["Exports"])


@router.get("/timetable/{timetable_id}/pdf")
def export_timetable_pdf(
    timetable_id: int,
    scope: str = Query(default="batch", pattern="^(batch|faculty|room|department)$"),
    entity_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    pdf_bytes = generate_timetable_pdf(db, timetable_id, scope=scope, entity_id=entity_id)
    filename = f"schedulix_timetable_{timetable_id}_{scope}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/timetable/{timetable_id}/ics")
def export_timetable_ics(
    timetable_id: int,
    scope: str = Query(default="batch", pattern="^(batch|faculty|session)$"),
    entity_id: Optional[int] = Query(default=None),
    session_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    ics_text = generate_timetable_ics(
        db,
        timetable_id,
        scope=scope,
        entity_id=entity_id,
        session_id=session_id,
    )
    filename = f"schedulix_timetable_{timetable_id}_{scope}.ics"
    return Response(
        content=ics_text,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

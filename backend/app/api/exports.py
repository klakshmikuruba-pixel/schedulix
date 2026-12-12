from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.auth import require_admin
from app.database.session import get_db
from app.exports.pdf_export import generate_timetable_pdf

router = APIRouter(
    prefix="/api/export",
    tags=["Exports"],
    dependencies=[Depends(require_admin)],
)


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

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.auth import require_admin
from app.database.session import get_db
from app.services.csv_import_service import (
    TEMPLATE_SCHEMAS,
    confirm_csv_import,
    generate_template_csv,
    preview_csv_import,
)

router = APIRouter(
    prefix="/api/import",
    tags=["CSV Import"],
    dependencies=[Depends(require_admin)],
)


class ImportConfirmRequest(BaseModel):
    preview_id: str


@router.get("/templates")
def list_templates() -> dict:
    """List supported CSV import entities and their headers."""
    return {
        "templates": [
            {"entity_type": k, "headers": v, "download_url": f"/api/import/templates/{k}"}
            for k, v in TEMPLATE_SCHEMAS.items()
        ]
    }


@router.get("/templates/{entity_type}")
def download_template(entity_type: str) -> Response:
    """Download a CSV template with headers and a sample row."""
    csv_text = generate_template_csv(entity_type)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{entity_type}_template.csv"'},
    )


@router.post("/preview")
async def preview_import(
    entity_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    """Upload and validate a CSV file without committing changes."""
    content = await file.read()
    return preview_csv_import(db, entity_type.strip(), content)


@router.post("/confirm")
def confirm_import(payload: ImportConfirmRequest, db: Session = Depends(get_db)) -> dict:
    """Confirm and import validated rows from a previous preview."""
    return confirm_csv_import(db, payload.preview_id)

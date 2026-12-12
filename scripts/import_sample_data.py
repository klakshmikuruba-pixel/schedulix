"""Import all sample_data CSV files through Schedulix's authoritative CSV ingestion service."""
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
SAMPLE_DIR = ROOT_DIR / "sample_data"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import SessionLocal  # noqa: E402
from app.services.audit_service import get_or_create_active_config  # noqa: E402
from app.services.csv_import_service import confirm_csv_import, preview_csv_import  # noqa: E402

IMPORT_ORDER = [
    ("departments", "departments.csv"),
    ("rooms", "rooms.csv"),
    ("batches", "batches.csv"),
    ("subjects", "subjects.csv"),
    ("faculty", "faculty.csv"),
    ("faculty_availability", "faculty_availability.csv"),
]


def import_all_sample_data() -> None:
    db = SessionLocal()
    try:
        get_or_create_active_config(db)
        for entity_type, filename in IMPORT_ORDER:
            path = SAMPLE_DIR / filename
            if not path.exists():
                raise FileNotFoundError(f"Missing sample CSV file: {path}")
            preview = preview_csv_import(db, entity_type, path.read_bytes())
            if preview["valid_count"] > 0:
                result = confirm_csv_import(db, preview["preview_id"])
                print(
                    f"[{entity_type}] imported={result['imported_count']} rejected={result['rejected_count']}"
                )
            else:
                print(
                    f"[{entity_type}] skipped (valid=0, rejected={preview['invalid_count']} — likely already imported)"
                )
    finally:
        db.close()


if __name__ == "__main__":
    import_all_sample_data()

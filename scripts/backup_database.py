"""Create a safe point-in-time backup of the local SQLite database."""
from datetime import datetime
from pathlib import Path
import sqlite3
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402


def backup_database(destination: Path | None = None) -> Path:
    settings = get_settings()
    db_path = settings.sqlite_db_path
    if db_path is None:
        raise RuntimeError(f"Configured database is not a file-backed SQLite DB: {settings.resolved_database_url}")
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite database not found at {db_path}")

    if destination is None:
        backup_dir = db_path.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        destination = backup_dir / f"schedulix_backup_{stamp}.db"
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)

    src = sqlite3.connect(str(db_path))
    dst = sqlite3.connect(str(destination))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    print(f"SQLite backup created successfully: {destination}")
    return destination


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    backup_database(target)

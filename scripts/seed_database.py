"""One-command database initialization (migrations + sample dataset import)."""
from pathlib import Path
import subprocess
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
PYTHON_EXE = sys.executable

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def main() -> None:
    print("Running Alembic migrations in backend/...")
    subprocess.run(
        [PYTHON_EXE, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        check=True,
    )

    from seed_semesters import seed_all_semesters  # noqa: E402
    from import_sample_data import import_all_sample_data  # noqa: E402

    print("Ensuring all 8 semesters exist for academic years...")
    seed_all_semesters()

    print("Importing sample dataset into SQLite...")
    import_all_sample_data()
    print("Database initialization and sample seeding complete.")


if __name__ == "__main__":
    main()

"""Idempotently provision demo Faculty Portal login accounts for existing active faculty."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Dict, List

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session, joinedload  # noqa: E402

from app.core.config import DATA_DIR, get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.models import Faculty, User  # noqa: E402
from app.services.audit_service import record_audit_log  # noqa: E402

TESTING_DEPT_CODES = {"TEST", "CSVTEST"}


@dataclass
class FacultyProvisionResult:
    faculty_id: int
    name: str
    email: str
    department_code: str
    outcome: str  # "created" | "exists" | "skipped_inactive" | "skipped_test_dept" | "skipped_email_conflict"


def _is_testing_department(fac: Faculty) -> bool:
    if not fac.department:
        return False
    code = (fac.department.code or "").strip().upper()
    name = (fac.department.name or "").strip().lower()
    return code in TESTING_DEPT_CODES or "test" in name


def seed_demo_faculty_accounts(
    db: Session, password: str, include_test: bool = False
) -> List[FacultyProvisionResult]:
    """
    Create missing linked `faculty` User accounts for eligible active Faculty rows.
    Never overwrites existing users/passwords, never reactivates inactive faculty,
    and never stores plaintext passwords.
    """
    if not password or len(password) < 6:
        raise ValueError(
            "DEMO_FACULTY_PASSWORD must be configured in backend/.env (at least 6 characters)."
        )

    faculty_rows = (
        db.query(Faculty)
        .options(joinedload(Faculty.department), joinedload(Faculty.user_account))
        .order_by(Faculty.id.asc())
        .all()
    )
    existing_users_by_email: Dict[str, User] = {
        u.email.strip().lower(): u for u in db.query(User).all()
    }

    results: List[FacultyProvisionResult] = []
    created_count = 0

    for fac in faculty_rows:
        dept_code = fac.department.code if fac.department else "-"
        norm_email = fac.email.strip().lower()

        if not include_test and _is_testing_department(fac):
            results.append(
                FacultyProvisionResult(
                    fac.id, fac.name, norm_email, dept_code, "skipped_test_dept"
                )
            )
            continue

        if fac.status != "active":
            results.append(
                FacultyProvisionResult(
                    fac.id, fac.name, norm_email, dept_code, "skipped_inactive"
                )
            )
            continue

        if fac.user_account is not None:
            results.append(
                FacultyProvisionResult(
                    fac.id, fac.name, fac.user_account.email, dept_code, "exists"
                )
            )
            continue

        existing_by_email = existing_users_by_email.get(norm_email)
        if existing_by_email is not None:
            # Avoid creating duplicate accounts or touching non-linked / admin credentials
            outcome = (
                "exists"
                if existing_by_email.role == "faculty" and existing_by_email.faculty_id == fac.id
                else "skipped_email_conflict"
            )
            results.append(
                FacultyProvisionResult(fac.id, fac.name, norm_email, dept_code, outcome)
            )
            continue

        user = User(
            email=norm_email,
            full_name=fac.name,
            password_hash=hash_password(password),
            role="faculty",
            faculty_id=fac.id,
            is_active=True,
        )
        db.add(user)
        existing_users_by_email[norm_email] = user
        created_count += 1
        results.append(
            FacultyProvisionResult(fac.id, fac.name, norm_email, dept_code, "created")
        )

    if created_count > 0:
        record_audit_log(
            db,
            entity_type="faculty_account",
            entity_id="bulk_seed",
            action="seed_demo_accounts",
            actor="cli",
            summary=f"Provisioned {created_count} demo faculty login account(s).",
            details={"created_count": created_count},
        )
        db.commit()

    return results


def write_local_credentials_guide(
    results: List[FacultyProvisionResult], password: str, output_path: Path
) -> None:
    """Write a local-only (gitignored) faculty demo credentials report without hashes."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    eligible = [r for r in results if r.outcome in ("created", "exists")]
    lines = [
        "# Schedulix Local Demo Faculty Credentials (Gitignored)",
        "",
        "Use these accounts on `/faculty/login` with the shared `DEMO_FACULTY_PASSWORD` from `backend/.env`.",
        "",
        f"Shared Demo Password (`DEMO_FACULTY_PASSWORD`): `{password}`",
        "",
        "| Faculty ID | Name | Department | Login Email | Account Status |",
        "|---:|---|---|---|---|",
    ]
    for r in eligible:
        status_label = "Created" if r.outcome == "created" else "Existing (preserved)"
        lines.append(f"| {r.faculty_id} | {r.name} | {r.department_code} | `{r.email}` | {status_label} |")
    lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create demo login accounts for active faculty.")
    parser.add_argument(
        "--include-test",
        action="store_true",
        help="Also provision accounts for testing departments (TEST/CSVTEST).",
    )
    args = parser.parse_args()

    settings = get_settings()
    password = settings.demo_faculty_password
    if not password or len(password) < 6:
        print(
            "ERROR: DEMO_FACULTY_PASSWORD is not set (or < 6 chars). "
            "Configure DEMO_FACULTY_PASSWORD in backend/.env and retry.",
            file=sys.stderr,
        )
        sys.exit(1)

    db = SessionLocal()
    try:
        results = seed_demo_faculty_accounts(db, password, include_test=args.include_test)
        guide_path = DATA_DIR / "DEMO_FACULTY_CREDENTIALS.md"
        write_local_credentials_guide(results, password, guide_path)

        print("Faculty Demo Account Provisioning Report:")
        print("-" * 78)
        for r in results:
            print(f"[{r.outcome.upper():22}] {r.department_code:6} | {r.name:24} | {r.email}")
        print("-" * 78)
        created = sum(1 for r in results if r.outcome == "created")
        exists = sum(1 for r in results if r.outcome == "exists")
        skipped_inactive = sum(1 for r in results if r.outcome == "skipped_inactive")
        skipped_test = sum(1 for r in results if r.outcome == "skipped_test_dept")
        print(
            f"Summary: total_scanned={len(results)}, created={created}, "
            f"already_existed={exists}, skipped_inactive={skipped_inactive}, skipped_test_dept={skipped_test}"
        )
        print(f"Local-only credentials guide written to: {guide_path}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

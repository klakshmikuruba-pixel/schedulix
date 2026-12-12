"""Idempotently create demo batches (Sections A & B) across Semesters 1-8 for academic departments."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Dict, List, Set, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session  # noqa: E402

from app.database.session import SessionLocal  # noqa: E402
from app.models import AcademicYear, Batch, Department, Room, Semester  # noqa: E402
from app.services.audit_service import record_audit_log  # noqa: E402

TESTING_DEPT_CODES = {"TEST", "CSVTEST"}
DEFAULT_STRENGTHS: Dict[str, Tuple[int, int]] = {
    "CSE": (55, 52),
    "ECE": (48, 46),
    "ME": (50, 45),
}


@dataclass
class BatchSeedItem:
    department_code: str
    semester_number: int
    semester_id: int
    batch_name: str
    section: str
    student_count: int
    outcome: str  # "created" | "preserved"


def _is_testing_department(dept: Department) -> bool:
    code = (dept.code or "").strip().upper()
    name = (dept.name or "").strip().lower()
    return (
        code in TESTING_DEPT_CODES
        or "test" in name
        or "import" in name
    )


def seed_demo_batches(db: Session) -> Dict[str, object]:
    """
    Create missing A/B demo batches for Semesters 1-8 across active non-test departments.
    Uses actual SQLite DB IDs and never modifies or duplicates existing batches, years, or semesters.
    """
    before_total = db.query(Batch).count()

    year = (
        db.query(AcademicYear)
        .filter(AcademicYear.is_current.is_(True))
        .order_by(AcademicYear.id.asc())
        .first()
    ) or (db.query(AcademicYear).order_by(AcademicYear.id.asc()).first())
    if not year:
        raise RuntimeError("No AcademicYear found in database. Run seed_semesters.py first.")

    semesters = (
        db.query(Semester)
        .filter(Semester.academic_year_id == year.id, Semester.semester_number.between(1, 8))
        .order_by(Semester.semester_number.asc(), Semester.id.asc())
        .all()
    )
    sem_by_num: Dict[int, Semester] = {s.semester_number: s for s in semesters}
    if len(sem_by_num) < 8:
        raise RuntimeError(
            f"Expected Semesters 1-8 for academic year '{year.name}', found {sorted(sem_by_num.keys())}. Run seed_semesters.py first."
        )

    departments = (
        db.query(Department)
        .filter(Department.status == "active")
        .order_by(Department.id.asc())
        .all()
    )
    eligible_depts = [d for d in departments if not _is_testing_department(d)]
    skipped_depts = [d.code for d in departments if _is_testing_department(d)]

    # Keep student strengths realistic & safely within active room capacities
    active_room_caps = [
        r.capacity
        for r in db.query(Room).filter(Room.operational_status == "active").all()
        if r.capacity and r.capacity > 0
    ]
    max_safe_cap = min(active_room_caps) if active_room_caps else 60

    existing_batches = db.query(Batch).all()
    existing_keys: Set[Tuple[int, int, int, str]] = {
        (b.department_id, b.academic_year_id, b.semester_id, b.section.strip().upper())
        for b in existing_batches
    }
    existing_names: Set[str] = {b.name.strip().lower() for b in existing_batches}

    items: List[BatchSeedItem] = []
    created_count = 0

    for dept in eligible_depts:
        a_default, b_default = DEFAULT_STRENGTHS.get(dept.code.upper(), (50, 48))
        strength_by_section = {
            "A": min(a_default, max_safe_cap),
            "B": min(b_default, max_safe_cap),
        }

        for sem_num in range(1, 9):
            sem = sem_by_num[sem_num]
            for section in ("A", "B"):
                key = (dept.id, year.id, sem.id, section)
                candidate_name = f"{dept.code.upper()}-{sem_num}{section}"

                if key in existing_keys or candidate_name.lower() in existing_names:
                    existing_match = next(
                        (
                            b
                            for b in existing_batches
                            if (
                                b.department_id == dept.id
                                and b.academic_year_id == year.id
                                and b.semester_id == sem.id
                                and b.section.strip().upper() == section
                            )
                            or b.name.strip().lower() == candidate_name.lower()
                        ),
                        None,
                    )
                    items.append(
                        BatchSeedItem(
                            department_code=dept.code,
                            semester_number=sem_num,
                            semester_id=sem.id,
                            batch_name=existing_match.name if existing_match else candidate_name,
                            section=section,
                            student_count=(
                                existing_match.student_count
                                if existing_match
                                else strength_by_section[section]
                            ),
                            outcome="preserved",
                        )
                    )
                    continue

                batch = Batch(
                    name=candidate_name,
                    department_id=dept.id,
                    academic_year_id=year.id,
                    semester_id=sem.id,
                    section=section,
                    student_count=strength_by_section[section],
                    status="active",
                )
                db.add(batch)
                existing_keys.add(key)
                existing_names.add(candidate_name.lower())
                created_count += 1
                items.append(
                    BatchSeedItem(
                        department_code=dept.code,
                        semester_number=sem_num,
                        semester_id=sem.id,
                        batch_name=candidate_name,
                        section=section,
                        student_count=strength_by_section[section],
                        outcome="created",
                    )
                )

    if created_count > 0:
        record_audit_log(
            db,
            entity_type="batch",
            entity_id="bulk_seed",
            action="seed_demo_batches",
            actor="cli",
            summary=f"Created {created_count} demo batch(es) across Semesters 1-8 for academic departments.",
            details={"created_count": created_count, "academic_year": year.name},
        )
        db.commit()

    after_total = db.query(Batch).count()
    return {
        "academic_year": year.name,
        "before_total": before_total,
        "after_total": after_total,
        "created_count": created_count,
        "skipped_test_departments": skipped_depts,
        "items": items,
    }


def main() -> None:
    db = SessionLocal()
    try:
        summary = seed_demo_batches(db)
        items: List[BatchSeedItem] = summary["items"]  # type: ignore[assignment]

        print(f"Academic Year: {summary['academic_year']}")
        print(f"Skipped testing/import departments: {summary['skipped_test_departments']}")
        print("-" * 78)

        grouped: Dict[str, Dict[int, List[BatchSeedItem]]] = {}
        for item in items:
            grouped.setdefault(item.department_code, {}).setdefault(item.semester_number, []).append(item)

        for dept_code, by_sem in grouped.items():
            dept_created = sum(1 for sem_list in by_sem.values() for x in sem_list if x.outcome == "created")
            dept_preserved = sum(1 for sem_list in by_sem.values() for x in sem_list if x.outcome == "preserved")
            print(f"Department {dept_code} (created={dept_created}, preserved={dept_preserved}):")
            for sem_num in sorted(by_sem.keys()):
                entries = ", ".join(
                    f"{x.batch_name}[{x.outcome}, str={x.student_count}]" for x in by_sem[sem_num]
                )
                sem_id = by_sem[sem_num][0].semester_id
                print(f"  Sem {sem_num} (semester_id={sem_id}): {entries}")

        print("-" * 78)
        print(
            f"Summary: batches_before={summary['before_total']}, "
            f"created={summary['created_count']}, batches_after={summary['after_total']}"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()

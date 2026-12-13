"""Idempotently seed a complete 8-semester demo dataset across CSE, ECE, and ME into SQLite.

Reads CSV definitions from ``sample_data/curriculum/`` without touching or
overwriting existing Semester 3 subjects, faculty records, credentials, or
existing batch IDs. Safe to execute repeatedly.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import sys
from typing import Dict, List, Set, Tuple

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]
CURRICULUM_DIR = ROOT_DIR / "sample_data" / "curriculum"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session  # noqa: E402

from app.database.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AcademicYear,
    Batch,
    Department,
    Faculty,
    FacultyAvailability,
    FacultySubjectQualification,
    Semester,
    Subject,
)
from app.services.audit_service import (  # noqa: E402
    ensure_semesters_for_academic_year,
    get_or_create_active_config,
    record_audit_log,
)
from app.utils.time_utils import normalize_day_name  # noqa: E402

DEMO_DEPARTMENTS = ("cse", "ece", "me")


@dataclass
class CurriculumSeedReport:
    batches_created: int = 0
    batches_preserved: int = 0
    subjects_created: int = 0
    subjects_preserved: int = 0
    faculty_created: int = 0
    faculty_preserved: int = 0
    availability_created: int = 0
    availability_preserved: int = 0
    qualifications_created: int = 0
    qualifications_preserved: int = 0
    subjects_created_by_dept_sem: Dict[Tuple[str, int], int] = field(
        default_factory=lambda: defaultdict(int)
    )


def _split_list(raw: str) -> List[str]:
    if not raw:
        return []
    return [part.strip() for part in raw.split(";") if part.strip()]


def _parse_bool(raw: str, default: bool = False) -> bool:
    val = (raw or "").strip().lower()
    if val in ("true", "1", "yes"):
        return True
    if val in ("false", "0", "no"):
        return False
    return default


def seed_full_curriculum_demo(db: Session) -> CurriculumSeedReport:
    """
    Idempotently seed batches, subjects, faculty, availability, and qualifications
    for Semesters 1-8 across CSE, ECE, and ME while preserving all existing records.
    """
    if not CURRICULUM_DIR.exists():
        raise FileNotFoundError(f"Curriculum dataset directory not found: {CURRICULUM_DIR}")

    report = CurriculumSeedReport()
    config = get_or_create_active_config(db)

    year = (
        db.query(AcademicYear)
        .filter(AcademicYear.is_current.is_(True))
        .order_by(AcademicYear.id.asc())
        .first()
    ) or (db.query(AcademicYear).order_by(AcademicYear.id.asc()).first())
    if not year:
        raise RuntimeError("No AcademicYear found in database.")

    sems = ensure_semesters_for_academic_year(db, year.id)
    sem_by_num: Dict[int, Semester] = {s.semester_number: s for s in sems}

    dept_by_code: Dict[str, Department] = {
        d.code.strip().upper(): d for d in db.query(Department).all()
    }
    for req_dept in ("CSE", "ECE", "ME"):
        if req_dept not in dept_by_code:
            raise RuntimeError(
                f"Required department '{req_dept}' not found in SQLite. Seed base departments first."
            )

    # 1. Batches (reuse existing batches, create only missing A/B batches)
    existing_batches = db.query(Batch).all()
    batch_keys: Set[Tuple[int, int, int, str]] = {
        (b.department_id, b.academic_year_id, b.semester_id, b.section.strip().upper())
        for b in existing_batches
    }
    batch_names: Set[str] = {b.name.strip().lower() for b in existing_batches}

    batches_csv = CURRICULUM_DIR / "batches_all_semesters.csv"
    with batches_csv.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            dept = dept_by_code.get(row["department_code"].strip().upper())
            sem_num = int(row["semester"])
            sem = sem_by_num.get(sem_num)
            if not dept or not sem:
                continue
            section = row["section"].strip().upper()
            key = (dept.id, year.id, sem.id, section)
            name = row["name"].strip()
            if key in batch_keys or name.lower() in batch_names:
                report.batches_preserved += 1
                continue
            batch = Batch(
                name=name,
                department_id=dept.id,
                academic_year_id=year.id,
                semester_id=sem.id,
                section=section,
                student_count=int(row["student_count"]),
                status=(row.get("status") or "active").strip().lower(),
            )
            db.add(batch)
            batch_keys.add(key)
            batch_names.add(name.lower())
            report.batches_created += 1
    db.flush()

    # 2. Subjects (preserve existing Semester 3 and manually added subjects untouched)
    subject_by_code: Dict[str, Subject] = {
        s.code.strip().upper(): s for s in db.query(Subject).all()
    }
    for dept_dir in DEMO_DEPARTMENTS:
        subj_csv = CURRICULUM_DIR / dept_dir / "subjects.csv"
        with subj_csv.open("r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                code = row["code"].strip().upper()
                dept_code = row["department_code"].strip().upper()
                sem_num = int(row["semester"])
                if code in subject_by_code:
                    report.subjects_preserved += 1
                    continue
                dept = dept_by_code[dept_code]
                sem = sem_by_num[sem_num]
                subj = Subject(
                    code=code,
                    name=row["name"].strip(),
                    department_id=dept.id,
                    semester_id=sem.id,
                    semester_number=sem_num,
                    subject_type=(row.get("subject_type") or "theory").strip().lower(),
                    weekly_lecture_hours=int(row["weekly_lecture_hours"]),
                    weekly_laboratory_hours=int(row["weekly_laboratory_hours"]),
                    lecture_duration=int(row.get("lecture_duration") or 60),
                    laboratory_duration=int(row.get("laboratory_duration") or 120),
                    required_room_type=(row.get("required_room_type") or "Classroom").strip(),
                    required_lab_room_type=(
                        row.get("required_lab_room_type") or "Computer Laboratory"
                    ).strip(),
                    equipment_requirements=_split_list(row.get("equipment_requirements", "")),
                    is_demanding=_parse_bool(row.get("is_demanding", "false")),
                )
                db.add(subj)
                db.flush()
                subject_by_code[code] = subj
                report.subjects_created += 1
                report.subjects_created_by_dept_sem[(dept_code, sem_num)] += 1

    # 3. Faculty (preserve existing Semester 3 faculty and login accounts untouched)
    faculty_by_email: Dict[str, Faculty] = {
        f.email.strip().lower(): f for f in db.query(Faculty).all()
    }
    existing_faculty_emails: Set[str] = set(faculty_by_email.keys())

    for dept_dir in DEMO_DEPARTMENTS:
        fac_csv = CURRICULUM_DIR / dept_dir / "faculty.csv"
        with fac_csv.open("r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                email = row["email"].strip().lower()
                if email in faculty_by_email:
                    report.faculty_preserved += 1
                    continue
                dept = dept_by_code[row["department_code"].strip().upper()]
                fac = Faculty(
                    name=row["name"].strip(),
                    email=email,
                    department_id=dept.id,
                    designation=(row.get("designation") or "Assistant Professor").strip(),
                    max_weekly_workload=int(row.get("max_weekly_workload") or 18),
                    unavailable_days=[
                        normalize_day_name(d) for d in _split_list(row.get("unavailable_days", ""))
                    ],
                    unavailable_time_slots=[],
                    status=(row.get("status") or "active").strip().lower(),
                )
                db.add(fac)
                db.flush()
                faculty_by_email[email] = fac
                report.faculty_created += 1

    # 4. Faculty Availability (only add missing windows; preserve pre-existing faculty windows)
    existing_avail_keys: Set[Tuple[int, str, str, str]] = {
        (w.faculty_id, w.day_of_week, w.start_time, w.end_time)
        for w in db.query(FacultyAvailability).all()
    }
    for dept_dir in DEMO_DEPARTMENTS:
        avail_csv = CURRICULUM_DIR / dept_dir / "faculty_availability.csv"
        with avail_csv.open("r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                email = row["faculty_email"].strip().lower()
                fac = faculty_by_email.get(email)
                if not fac:
                    continue
                day = normalize_day_name(row["day_of_week"])
                start_t = row["start_time"].strip()
                end_t = row["end_time"].strip()
                key = (fac.id, day, start_t, end_t)
                if key in existing_avail_keys:
                    report.availability_preserved += 1
                    continue
                db.add(
                    FacultyAvailability(
                        faculty_id=fac.id,
                        day_of_week=day,
                        start_time=start_t,
                        end_time=end_t,
                        is_available=_parse_bool(row.get("is_available", "true"), default=True),
                        preference_weight=int(row.get("preference_weight") or 1),
                    )
                )
                existing_avail_keys.add(key)
                report.availability_created += 1
    db.flush()

    # 5. Faculty-Subject Qualifications (idempotent, never altering existing links)
    existing_quals: Set[Tuple[int, int]] = {
        (q.faculty_id, q.subject_id) for q in db.query(FacultySubjectQualification).all()
    }
    qual_csv = CURRICULUM_DIR / "faculty_subject_qualifications.csv"
    with qual_csv.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            email = row["faculty_email"].strip().lower()
            code = row["subject_code"].strip().upper()
            fac = faculty_by_email.get(email)
            subj = subject_by_code.get(code)
            if not fac or not subj:
                continue
            key = (fac.id, subj.id)
            if key in existing_quals:
                report.qualifications_preserved += 1
                continue
            db.add(
                FacultySubjectQualification(
                    faculty_id=fac.id,
                    subject_id=subj.id,
                    proficiency_level=(row.get("proficiency_level") or "primary").strip(),
                )
            )
            existing_quals.add(key)
            report.qualifications_created += 1

    total_created = (
        report.batches_created
        + report.subjects_created
        + report.faculty_created
        + report.availability_created
        + report.qualifications_created
    )
    if total_created > 0:
        record_audit_log(
            db,
            entity_type="curriculum_demo",
            entity_id=config.id,
            action="seed_full_curriculum_demo",
            actor="cli",
            summary=(
                f"Seeded 8-semester demo dataset: +{report.subjects_created} subjects, "
                f"+{report.faculty_created} faculty, +{report.qualifications_created} qualifications, "
                f"+{report.availability_created} availability rows, +{report.batches_created} batches."
            ),
        )

    db.commit()
    return report


def main() -> None:
    db = SessionLocal()
    try:
        report = seed_full_curriculum_demo(db)
        print("=== Schedulix Full 8-Semester Curriculum Demo Seed Report ===")
        print(f"Batches       : created={report.batches_created}, preserved={report.batches_preserved}")
        print(f"Subjects      : created={report.subjects_created}, preserved={report.subjects_preserved}")
        print(f"Faculty       : created={report.faculty_created}, preserved={report.faculty_preserved}")
        print(
            f"Availability  : created={report.availability_created}, preserved={report.availability_preserved}"
        )
        print(
            f"Qualifications: created={report.qualifications_created}, preserved={report.qualifications_preserved}"
        )
        if report.subjects_created_by_dept_sem:
            print("\nNew Subjects Created by Department & Semester:")
            for (dept_code, sem_num) in sorted(report.subjects_created_by_dept_sem):
                cnt = report.subjects_created_by_dept_sem[(dept_code, sem_num)]
                print(f"  {dept_code:3s} | Semester {sem_num}: +{cnt}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()

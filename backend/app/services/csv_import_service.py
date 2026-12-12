import csv
import io
import uuid
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models import (
    AcademicYear,
    Batch,
    Department,
    Faculty,
    FacultyAvailability,
    FacultySubjectQualification,
    Room,
    Semester,
    Subject,
)
from app.schemas.academic import VALID_ROOM_TYPES
from app.services.audit_service import get_or_create_active_config, record_audit_log
from app.utils.time_utils import normalize_day_name, parse_time_minutes

TEMPLATE_SCHEMAS: Dict[str, List[str]] = {
    "departments": ["code", "name", "description", "status"],
    "rooms": ["name", "building", "room_type", "capacity", "equipment", "operational_status"],
    "batches": [
        "name",
        "department_code",
        "academic_year",
        "semester",
        "section",
        "student_count",
        "status",
    ],
    "subjects": [
        "code",
        "name",
        "department_code",
        "semester",
        "subject_type",
        "weekly_lecture_hours",
        "weekly_laboratory_hours",
        "lecture_duration",
        "laboratory_duration",
        "required_room_type",
        "required_lab_room_type",
        "equipment_requirements",
        "is_demanding",
    ],
    "faculty": [
        "name",
        "email",
        "department_code",
        "designation",
        "max_weekly_workload",
        "qualified_subject_codes",
        "unavailable_days",
        "status",
    ],
    "faculty_availability": [
        "faculty_email",
        "day_of_week",
        "start_time",
        "end_time",
        "is_available",
        "preference_weight",
    ],
}

SAMPLE_TEMPLATE_ROWS: Dict[str, List[str]] = {
    "departments": ["CSE", "Computer Science and Engineering", "Core CS Department", "active"],
    "rooms": ["LH-101", "Academic Block A", "Classroom", "65", "Projector;Smart Board", "active"],
    "batches": ["CSE-3A", "CSE", "2026-2027", "3", "A", "55", "active"],
    "subjects": [
        "CS301",
        "Data Structures",
        "CSE",
        "3",
        "theory_and_lab",
        "3",
        "2",
        "60",
        "120",
        "Classroom",
        "Computer Laboratory",
        "Projector;PC Workstations",
        "true",
    ],
    "faculty": [
        "Dr. Anita Sharma",
        "anita.sharma@schedulix.edu",
        "CSE",
        "Professor",
        "18",
        "CS301;CS302",
        "Friday",
        "active",
    ],
    "faculty_availability": [
        "anita.sharma@schedulix.edu",
        "Monday",
        "09:00",
        "17:00",
        "true",
        "1",
    ],
}

# In-memory preview store keyed by preview_id
_PREVIEW_CACHE: Dict[str, Dict[str, Any]] = {}


def generate_template_csv(entity_type: str) -> str:
    """Return CSV template text with headers and one example row."""
    if entity_type not in TEMPLATE_SCHEMAS:
        raise ValidationDomainError(f"Unsupported CSV template entity '{entity_type}'.")
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(TEMPLATE_SCHEMAS[entity_type])
    writer.writerow(SAMPLE_TEMPLATE_ROWS[entity_type])
    return output.getvalue()


def _parse_bool(raw: str, default: bool = False) -> Optional[bool]:
    val = (raw or "").strip().lower()
    if val == "":
        return default
    if val in ("true", "1", "yes", "y"):
        return True
    if val in ("false", "0", "no", "n"):
        return False
    return None


def _parse_int(raw: str, field: str, min_val: int = 0) -> Tuple[Optional[int], Optional[str]]:
    val = (raw or "").strip()
    if not val:
        return None, f"{field} is required."
    try:
        num = int(val)
        if num < min_val:
            return None, f"{field} must be >= {min_val}."
        return num, None
    except ValueError:
        return None, f"{field} must be an integer (got '{raw}')."


def _build_error_csv(headers: List[str], invalid_rows: List[Dict[str, Any]]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["row_number"] + headers + ["error_reason"])
    for item in invalid_rows:
        raw = item.get("raw", {})
        writer.writerow(
            [item["row_number"]] + [raw.get(h, "") for h in headers] + ["; ".join(item["errors"])]
        )
    return output.getvalue()


def _split_list(raw: str) -> List[str]:
    if not raw or not raw.strip():
        return []
    sep = ";" if ";" in raw else "|"
    return [part.strip() for part in raw.split(sep) if part.strip()]


def preview_csv_import(db: Session, entity_type: str, csv_bytes: bytes) -> Dict[str, Any]:
    """Parse, validate, detect duplicates/FK issues, and prepare preview for confirmation."""
    if entity_type not in TEMPLATE_SCHEMAS:
        raise ValidationDomainError(
            f"Unsupported entity_type '{entity_type}'. Allowed: {', '.join(TEMPLATE_SCHEMAS.keys())}"
        )

    try:
        text = csv_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationDomainError(f"File must be UTF-8 encoded CSV: {exc}") from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValidationDomainError("CSV file is empty or missing header row.")

    actual_headers = [h.strip() for h in reader.fieldnames if h is not None]
    required_headers = TEMPLATE_SCHEMAS[entity_type]
    missing_headers = [h for h in required_headers if h not in actual_headers]
    if missing_headers:
        raise ValidationDomainError(
            f"Missing required CSV headers for {entity_type}: {', '.join(missing_headers)}",
            details={"missing_headers": missing_headers, "expected_headers": required_headers},
        )

    # Preload lookup maps for FK and duplicate checks
    config = get_or_create_active_config(db)
    dept_by_code = {d.code.upper(): d for d in db.query(Department).all()}
    dept_by_name = {d.name.lower(): d for d in db.query(Department).all()}
    room_keys = {(r.name.lower(), r.building.lower()) for r in db.query(Room).all()}
    batch_names = {b.name.lower() for b in db.query(Batch).all()}
    subject_by_code = {s.code.upper(): s for s in db.query(Subject).all()}
    faculty_by_email = {f.email.lower(): f for f in db.query(Faculty).all()}
    years_by_name = {y.name.lower(): y for y in db.query(AcademicYear).all()}
    semesters = db.query(Semester).all()

    valid_rows: List[Dict[str, Any]] = []
    invalid_rows: List[Dict[str, Any]] = []
    seen_keys: set = set()

    for idx, raw_row in enumerate(reader, start=2):
        row = {k.strip(): (v.strip() if isinstance(v, str) else "") for k, v in raw_row.items() if k}
        errors: List[str] = []
        parsed: Dict[str, Any] = {}

        if entity_type == "departments":
            code = row.get("code", "").upper()
            name = row.get("name", "")
            status_val = (row.get("status") or "active").lower()
            if not code:
                errors.append("code is required.")
            if not name:
                errors.append("name is required.")
            if status_val not in ("active", "inactive"):
                errors.append("status must be 'active' or 'inactive'.")
            if code and (code in dept_by_code or ("code", code) in seen_keys):
                errors.append(f"Duplicate department code '{code}'.")
            if name and (name.lower() in dept_by_name or ("name", name.lower()) in seen_keys):
                errors.append(f"Duplicate department name '{name}'.")
            if not errors:
                seen_keys.add(("code", code))
                seen_keys.add(("name", name.lower()))
                parsed = {
                    "code": code,
                    "name": name,
                    "description": row.get("description") or None,
                    "status": status_val,
                }

        elif entity_type == "rooms":
            name = row.get("name", "")
            building = row.get("building", "") or "Main Block"
            room_type = row.get("room_type", "")
            cap, cap_err = _parse_int(row.get("capacity", ""), "capacity", 1)
            op_status = (row.get("operational_status") or "active").lower()
            if not name:
                errors.append("name is required.")
            if room_type not in VALID_ROOM_TYPES:
                errors.append(f"room_type must be one of: {', '.join(VALID_ROOM_TYPES)}.")
            if cap_err:
                errors.append(cap_err)
            if op_status not in ("active", "maintenance", "inactive"):
                errors.append("operational_status must be active, maintenance, or inactive.")
            key = (name.lower(), building.lower())
            if name and (key in room_keys or key in seen_keys):
                errors.append(f"Duplicate room '{name}' in building '{building}'.")
            if not errors:
                seen_keys.add(key)
                parsed = {
                    "name": name,
                    "building": building,
                    "room_type": room_type,
                    "capacity": cap,
                    "equipment": _split_list(row.get("equipment", "")),
                    "operational_status": op_status,
                }

        elif entity_type == "batches":
            name = row.get("name", "")
            dept_code = row.get("department_code", "").upper()
            year_name = row.get("academic_year", "")
            sem_raw = row.get("semester", "")
            section = (row.get("section") or "A").upper()
            count, count_err = _parse_int(row.get("student_count", ""), "student_count", 1)
            status_val = (row.get("status") or "active").lower()

            if not name:
                errors.append("name is required.")
            elif name.lower() in batch_names or name.lower() in seen_keys:
                errors.append(f"Duplicate batch name '{name}'.")

            dept = dept_by_code.get(dept_code)
            if not dept:
                errors.append(f"Unknown department_code '{dept_code}'.")

            year_obj = years_by_name.get(year_name.lower())
            if not year_obj:
                errors.append(f"Unknown academic_year '{year_name}'.")

            sem_obj = None
            if year_obj:
                for s in semesters:
                    if s.academic_year_id == year_obj.id and (
                        str(s.semester_number) == sem_raw or s.name.lower() == sem_raw.lower()
                    ):
                        sem_obj = s
                        break
            if not sem_obj:
                errors.append(f"Unknown semester '{sem_raw}' for academic year '{year_name}'.")
            if count_err:
                errors.append(count_err)
            if status_val not in ("active", "inactive"):
                errors.append("status must be 'active' or 'inactive'.")

            if not errors and dept and year_obj and sem_obj:
                seen_keys.add(name.lower())
                parsed = {
                    "name": name,
                    "department_id": dept.id,
                    "department_code": dept.code,
                    "academic_year_id": year_obj.id,
                    "semester_id": sem_obj.id,
                    "section": section,
                    "student_count": count,
                    "status": status_val,
                }

        elif entity_type == "subjects":
            code = row.get("code", "").upper()
            name = row.get("name", "")
            dept_code = row.get("department_code", "").upper()
            sem_num, sem_err = _parse_int(row.get("semester", ""), "semester", 1)
            subj_type = (row.get("subject_type") or "theory").lower()
            lec_hrs, lec_err = _parse_int(row.get("weekly_lecture_hours", "0"), "weekly_lecture_hours", 0)
            lab_hrs, lab_err = _parse_int(row.get("weekly_laboratory_hours", "0"), "weekly_laboratory_hours", 0)
            lec_dur, ldur_err = _parse_int(row.get("lecture_duration", "60"), "lecture_duration", 30)
            lab_dur, labdur_err = _parse_int(row.get("laboratory_duration", "120"), "laboratory_duration", 60)
            req_room = row.get("required_room_type") or "Classroom"
            req_lab_room = row.get("required_lab_room_type") or "Computer Laboratory"
            is_demanding = _parse_bool(row.get("is_demanding", "false"), default=False)

            if not code:
                errors.append("code is required.")
            elif code in subject_by_code or code in seen_keys:
                errors.append(f"Duplicate subject code '{code}'.")
            if not name:
                errors.append("name is required.")
            dept = dept_by_code.get(dept_code)
            if not dept:
                errors.append(f"Unknown department_code '{dept_code}'.")
            for err in (sem_err, lec_err, lab_err, ldur_err, labdur_err):
                if err:
                    errors.append(err)
            if subj_type not in ("theory", "lab", "theory_and_lab"):
                errors.append("subject_type must be theory, lab, or theory_and_lab.")
            if req_room not in VALID_ROOM_TYPES:
                errors.append(f"required_room_type must be one of: {', '.join(VALID_ROOM_TYPES)}.")
            if req_lab_room and req_lab_room not in VALID_ROOM_TYPES:
                errors.append(f"required_lab_room_type must be one of: {', '.join(VALID_ROOM_TYPES)}.")
            if is_demanding is None:
                errors.append("is_demanding must be true or false.")

            if not errors and dept and sem_num is not None:
                sem_match = next(
                    (
                        s
                        for s in semesters
                        if s.semester_number == sem_num
                        and (config.academic_year_id is None or s.academic_year_id == config.academic_year_id)
                    ),
                    None,
                ) or next((s for s in semesters if s.semester_number == sem_num), None)
                seen_keys.add(code)
                parsed = {
                    "code": code,
                    "name": name,
                    "department_id": dept.id,
                    "semester_id": sem_match.id if sem_match else None,
                    "semester_number": sem_num,
                    "subject_type": subj_type,
                    "weekly_lecture_hours": lec_hrs,
                    "weekly_laboratory_hours": lab_hrs,
                    "lecture_duration": lec_dur,
                    "laboratory_duration": lab_dur,
                    "required_room_type": req_room,
                    "required_lab_room_type": req_lab_room,
                    "equipment_requirements": _split_list(row.get("equipment_requirements", "")),
                    "is_demanding": bool(is_demanding),
                }

        elif entity_type == "faculty":
            name = row.get("name", "")
            email = row.get("email", "").lower()
            dept_code = row.get("department_code", "").upper()
            designation = row.get("designation", "") or "Assistant Professor"
            max_load, load_err = _parse_int(row.get("max_weekly_workload", "18"), "max_weekly_workload", 1)
            status_val = (row.get("status") or "active").lower()
            qual_codes = [c.upper() for c in _split_list(row.get("qualified_subject_codes", ""))]
            unavail_days = [normalize_day_name(d) for d in _split_list(row.get("unavailable_days", ""))]

            if not name:
                errors.append("name is required.")
            if not email or "@" not in email:
                errors.append("Valid email is required.")
            elif email in faculty_by_email or email in seen_keys:
                errors.append(f"Duplicate faculty email '{email}'.")
            dept = dept_by_code.get(dept_code)
            if not dept:
                errors.append(f"Unknown department_code '{dept_code}'.")
            if load_err:
                errors.append(load_err)
            if status_val not in ("active", "inactive"):
                errors.append("status must be active or inactive.")

            qual_ids: List[int] = []
            for sc in qual_codes:
                subj = subject_by_code.get(sc)
                if not subj:
                    errors.append(f"Unknown qualified subject code '{sc}'.")
                else:
                    qual_ids.append(subj.id)

            if not errors and dept:
                seen_keys.add(email)
                parsed = {
                    "name": name,
                    "email": email,
                    "department_id": dept.id,
                    "designation": designation,
                    "max_weekly_workload": max_load,
                    "qualified_subject_ids": qual_ids,
                    "unavailable_days": unavail_days,
                    "status": status_val,
                }

        elif entity_type == "faculty_availability":
            email = row.get("faculty_email", "").lower()
            day = normalize_day_name(row.get("day_of_week", ""))
            start_t = row.get("start_time", "")
            end_t = row.get("end_time", "")
            is_avail = _parse_bool(row.get("is_available", "true"), default=True)
            pref_wt, wt_err = _parse_int(row.get("preference_weight", "0"), "preference_weight", -10)

            fac = faculty_by_email.get(email)
            if not fac:
                errors.append(f"Unknown faculty_email '{email}'.")
            if day not in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"):
                errors.append(f"Invalid day_of_week '{row.get('day_of_week', '')}'.")
            try:
                s_min = parse_time_minutes(start_t)
                e_min = parse_time_minutes(end_t)
                if s_min >= e_min:
                    errors.append("end_time must be after start_time.")
            except ValueError as exc:
                errors.append(str(exc))
            if is_avail is None:
                errors.append("is_available must be true or false.")
            if wt_err:
                errors.append(wt_err)

            if not errors and fac:
                parsed = {
                    "faculty_id": fac.id,
                    "faculty_email": email,
                    "day_of_week": day,
                    "start_time": start_t,
                    "end_time": end_t,
                    "is_available": bool(is_avail),
                    "preference_weight": pref_wt,
                }

        if errors:
            invalid_rows.append({"row_number": idx, "raw": row, "errors": errors})
        else:
            valid_rows.append({"row_number": idx, "raw": row, "parsed": parsed})

    preview_id = str(uuid.uuid4())
    error_csv = _build_error_csv(required_headers, invalid_rows) if invalid_rows else ""

    _PREVIEW_CACHE[preview_id] = {
        "entity_type": entity_type,
        "valid_rows": valid_rows,
        "invalid_rows": invalid_rows,
        "error_csv": error_csv,
    }

    return {
        "preview_id": preview_id,
        "entity_type": entity_type,
        "total_rows": len(valid_rows) + len(invalid_rows),
        "valid_count": len(valid_rows),
        "invalid_count": len(invalid_rows),
        "valid_rows": valid_rows[:100],
        "invalid_rows": invalid_rows,
        "error_csv": error_csv,
        "can_confirm": len(valid_rows) > 0,
    }


def confirm_csv_import(db: Session, preview_id: str) -> Dict[str, Any]:
    """Commit validated rows from a preview session into SQLite."""
    cached = _PREVIEW_CACHE.get(preview_id)
    if not cached:
        raise NotFoundError("ImportPreview", preview_id)

    # Ensure institutional defaults exist before importing
    get_or_create_active_config(db)

    entity_type = cached["entity_type"]
    valid_rows = cached["valid_rows"]
    invalid_rows = cached["invalid_rows"]
    imported_count = 0

    for item in valid_rows:
        data = item["parsed"]
        if entity_type == "departments":
            db.add(Department(**data))
        elif entity_type == "rooms":
            db.add(Room(**data))
        elif entity_type == "batches":
            batch_data = {k: v for k, v in data.items() if k != "department_code"}
            db.add(Batch(**batch_data))
        elif entity_type == "subjects":
            db.add(Subject(**data))
        elif entity_type == "faculty":
            qual_ids = data.get("qualified_subject_ids", [])
            fac = Faculty(
                name=data["name"],
                email=data["email"],
                department_id=data["department_id"],
                designation=data["designation"],
                max_weekly_workload=data["max_weekly_workload"],
                unavailable_days=data["unavailable_days"],
                status=data["status"],
            )
            db.add(fac)
            db.flush()
            for sid in qual_ids:
                db.add(FacultySubjectQualification(faculty_id=fac.id, subject_id=sid))
        elif entity_type == "faculty_availability":
            db.add(
                FacultyAvailability(
                    faculty_id=data["faculty_id"],
                    day_of_week=data["day_of_week"],
                    start_time=data["start_time"],
                    end_time=data["end_time"],
                    is_available=data["is_available"],
                    preference_weight=data["preference_weight"],
                )
            )
        imported_count += 1

    record_audit_log(
        db,
        entity_type=f"csv_import:{entity_type}",
        entity_id=preview_id,
        action="import",
        summary=f"Imported {imported_count} {entity_type} record(s), rejected {len(invalid_rows)}",
        details={"imported": imported_count, "rejected": len(invalid_rows)},
    )
    db.commit()
    _PREVIEW_CACHE.pop(preview_id, None)

    return {
        "entity_type": entity_type,
        "imported_count": imported_count,
        "rejected_count": len(invalid_rows),
        "invalid_rows": invalid_rows,
        "error_csv": cached["error_csv"],
        "message": f"Successfully imported {imported_count} {entity_type} record(s).",
    }

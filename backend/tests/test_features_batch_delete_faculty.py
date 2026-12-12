from pathlib import Path
import sys

from fastapi.testclient import TestClient

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.core.security import hash_password  # noqa: E402
from app.models import AuditLog, Batch, Department, Faculty, Timetable, User  # noqa: E402
from app.services.audit_service import ensure_semesters_for_academic_year  # noqa: E402
from create_demo_faculty_accounts import seed_demo_faculty_accounts  # noqa: E402
from seed_demo_batches import seed_demo_batches  # noqa: E402


def test_feature1_demo_faculty_accounts_idempotent_and_rbac(
    client: TestClient, anon_client: TestClient, db_session_factory
) -> None:
    # Seed academic config + departments + 3 faculty:
    # 1) active institutional faculty without account
    # 2) inactive faculty (must stay inactive, no login created/enabled)
    # 3) active faculty in TEST dept (skipped by default)
    # 4) active institutional faculty with pre-existing custom password (must NOT be overwritten)
    cfg = client.get("/api/configuration").json()
    cse = client.post(
        "/api/departments",
        json={"name": "Computer Science & Engineering", "code": "CSE", "status": "active"},
    ).json()
    test_dept = client.post(
        "/api/departments",
        json={"name": "Test Engineering", "code": "TEST", "status": "active"},
    ).json()

    f_anita = client.post(
        "/api/faculty",
        json={
            "name": "Dr. Anita Sharma",
            "email": "anita.sharma@schedulix.edu",
            "department_id": cse["id"],
            "designation": "Professor",
            "status": "active",
        },
    ).json()
    f_vikram = client.post(
        "/api/faculty",
        json={
            "name": "Prof. Vikram Mehta",
            "email": "vikram.mehta@schedulix.edu",
            "department_id": cse["id"],
            "designation": "Associate Professor",
            "status": "active",
        },
    ).json()
    f_inactive = client.post(
        "/api/faculty",
        json={
            "name": "Inactive Faculty",
            "email": "inactive.fac@schedulix.edu",
            "department_id": cse["id"],
            "designation": "Lecturer",
            "status": "inactive",
        },
    ).json()
    client.post(
        "/api/faculty",
        json={
            "name": "Test Faculty",
            "email": "test.fac@example.com",
            "department_id": test_dept["id"],
            "designation": "Tester",
            "status": "active",
        },
    )

    # Pre-create a custom password for Vikram that seeding must preserve
    db = db_session_factory()
    try:
        db.add(
            User(
                email="vikram.mehta@schedulix.edu",
                full_name="Prof. Vikram Mehta",
                password_hash=hash_password("VikramCustom#999"),
                role="faculty",
                faculty_id=f_vikram["id"],
                is_active=True,
            )
        )
        db.commit()

        # Run twice -> Anita created once, Vikram preserved, Inactive skipped, TEST skipped
        run1 = seed_demo_faculty_accounts(db, "DemoFaculty#2026")
        outcomes1 = {r.email: r.outcome for r in run1}
        assert outcomes1["anita.sharma@schedulix.edu"] == "created"
        assert outcomes1["vikram.mehta@schedulix.edu"] == "exists"
        assert outcomes1["inactive.fac@schedulix.edu"] == "skipped_inactive"
        assert outcomes1["test.fac@example.com"] == "skipped_test_dept"

        # Verify no plaintext passwords saved and Anita's faculty record stayed independent
        anita_user = db.query(User).filter(User.email == "anita.sharma@schedulix.edu").one()
        assert anita_user.password_hash != "DemoFaculty#2026"
        assert anita_user.role == "faculty"
        assert anita_user.faculty_id == f_anita["id"]
        assert db.get(Faculty, f_inactive["id"]).status == "inactive"

        run2 = seed_demo_faculty_accounts(db, "DemoFaculty#2026")
        outcomes2 = {r.email: r.outcome for r in run2}
        assert outcomes2["anita.sharma@schedulix.edu"] == "exists"
        assert outcomes2["vikram.mehta@schedulix.edu"] == "exists"
    finally:
        db.close()

    # Vikram's custom password was NOT overwritten, and demo password fails for Vikram
    assert (
        anon_client.post(
            "/api/auth/login",
            json={"email": "vikram.mehta@schedulix.edu", "password": "VikramCustom#999", "expected_role": "faculty"},
        ).status_code
        == 200
    )
    assert (
        anon_client.post(
            "/api/auth/login",
            json={"email": "vikram.mehta@schedulix.edu", "password": "DemoFaculty#2026", "expected_role": "faculty"},
        ).status_code
        == 401
    )

    # Anita logs in with demo password; wrong password & unknown email rejected
    assert (
        anon_client.post(
            "/api/auth/login",
            json={"email": "anita.sharma@schedulix.edu", "password": "wrong", "expected_role": "faculty"},
        ).status_code
        == 401
    )
    assert (
        anon_client.post(
            "/api/auth/login",
            json={"email": "nobody@schedulix.edu", "password": "DemoFaculty#2026", "expected_role": "faculty"},
        ).status_code
        == 401
    )

    login_anita = anon_client.post(
        "/api/auth/login",
        json={"email": "anita.sharma@schedulix.edu", "password": "DemoFaculty#2026", "expected_role": "faculty"},
    )
    assert login_anita.status_code == 200
    assert login_anita.json()["user"]["role"] == "faculty"
    anita_headers = {"Authorization": f"Bearer {login_anita.json()['access_token']}"}

    # Faculty sees own dashboard and cannot access Admin endpoints
    dash = anon_client.get("/api/faculty-portal/dashboard", headers=anita_headers)
    assert dash.status_code == 200
    assert dash.json()["faculty"]["id"] == f_anita["id"]
    assert anon_client.get("/api/departments", headers=anita_headers).status_code == 403

    # Even if an inactive faculty somehow gets a User account, login & portal access stay blocked
    db = db_session_factory()
    try:
        db.add(
            User(
                email="inactive.fac@schedulix.edu",
                full_name="Inactive Faculty",
                password_hash=hash_password("DemoFaculty#2026"),
                role="faculty",
                faculty_id=f_inactive["id"],
                is_active=True,
            )
        )
        db.commit()
    finally:
        db.close()

    assert (
        anon_client.post(
            "/api/auth/login",
            json={"email": "inactive.fac@schedulix.edu", "password": "DemoFaculty#2026", "expected_role": "faculty"},
        ).status_code
        == 401
    )


def test_feature2_timetable_deletion_rbac_audit_student_and_pdf(
    client: TestClient, anon_client: TestClient, db_session_factory
) -> None:
    cfg = client.get("/api/configuration").json()
    year_id = cfg["academic_year_id"]
    sem_id = cfg["semester_id"]

    dept = client.post(
        "/api/departments",
        json={"name": "Computer Science", "code": "CSE", "status": "active"},
    ).json()
    batch = client.post(
        "/api/batches",
        json={
            "name": "CSE-1A",
            "department_id": dept["id"],
            "academic_year_id": year_id,
            "semester_id": sem_id,
            "section": "A",
            "student_count": 50,
            "status": "active",
        },
    ).json()
    subj = client.post(
        "/api/subjects",
        json={
            "code": "CS101",
            "name": "Programming",
            "department_id": dept["id"],
            "semester_id": sem_id,
            "subject_type": "theory",
            "weekly_lecture_hours": 2,
            "weekly_laboratory_hours": 0,
            "required_room_type": "Classroom",
        },
    ).json()
    fac = client.post(
        "/api/faculty",
        json={
            "name": "Dr. Delete Test",
            "email": "deltest@schedulix.edu",
            "department_id": dept["id"],
            "qualified_subject_ids": [subj["id"]],
        },
    ).json()
    client.post(
        f"/api/faculty/{fac['id']}/account",
        json={"password": "FacultyDel#123", "is_active": True},
    )
    client.post(
        "/api/rooms",
        json={
            "name": "LH-101",
            "building": "Main",
            "room_type": "Classroom",
            "capacity": 65,
            "operational_status": "active",
        },
    )

    # Generate 2 timetables and publish the 1st
    tt1 = client.post(
        "/api/scheduling/generate",
        json={"name": "TT One", "academic_year_id": year_id, "semester_id": sem_id, "time_limit_seconds": 10},
    ).json()["timetable"]
    tt2 = client.post(
        "/api/scheduling/generate",
        json={"name": "TT Two", "academic_year_id": year_id, "semester_id": sem_id, "time_limit_seconds": 10},
    ).json()["timetable"]

    # Enriched metadata returned for confirmation UI
    assert tt1["academic_year_name"] == "2026-2027"
    assert tt1["semester_number"] == 1
    assert "CSE-1A" in tt1["batch_names"]

    assert client.post(f"/api/scheduling/timetables/{tt1['id']}/publish").status_code == 200
    assert anon_client.get(f"/api/student/timetable?batch_id={batch['id']}").json()["has_published_timetable"] is True

    # Faculty and unauthenticated users cannot delete timetables
    fac_login = anon_client.post(
        "/api/auth/login",
        json={"email": "deltest@schedulix.edu", "password": "FacultyDel#123", "expected_role": "faculty"},
    ).json()
    fac_headers = {"Authorization": f"Bearer {fac_login['access_token']}"}
    assert anon_client.delete(f"/api/scheduling/timetables/{tt1['id']}").status_code == 401
    assert anon_client.delete(f"/api/scheduling/timetables/{tt1['id']}", headers=fac_headers).status_code == 403

    # Admin deletes tt1 -> removed from list, detail, PDF export, and Student Portal, while tt2 & audit logs remain
    del_res = client.delete(f"/api/scheduling/timetables/{tt1['id']}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    remaining_ids = [t["id"] for t in client.get("/api/scheduling/timetables").json()]
    assert tt1["id"] not in remaining_ids
    assert tt2["id"] in remaining_ids

    assert client.get(f"/api/scheduling/timetables/{tt1['id']}").status_code == 404
    assert client.get(f"/api/export/timetable/{tt1['id']}/pdf").status_code == 404
    assert client.delete(f"/api/scheduling/timetables/{tt1['id']}").status_code == 404

    stu_after = anon_client.get(f"/api/student/timetable?batch_id={batch['id']}").json()
    assert stu_after["has_published_timetable"] is False

    # Academic records remain untouched and deletion audit log preserved
    assert len(client.get("/api/batches").json()) == 1
    db = db_session_factory()
    try:
        assert db.get(Timetable, tt1["id"]) is None
        assert db.get(Timetable, tt2["id"]) is not None
        del_audit = (
            db.query(AuditLog)
            .filter(
                AuditLog.entity_type == "timetable",
                AuditLog.entity_id == str(tt1["id"]),
                AuditLog.action == "delete",
            )
            .first()
        )
        assert del_audit is not None
        assert del_audit.actor == "admin@schedulix.edu"
    finally:
        db.close()


def test_feature3_seed_demo_batches_semesters_1_to_8_and_student_filtering(
    client: TestClient, anon_client: TestClient, db_session_factory
) -> None:
    cfg = client.get("/api/configuration").json()
    year_id = cfg["academic_year_id"]
    sems = client.get(f"/api/semesters?academic_year_id={year_id}").json()
    by_num = {s["semester_number"]: s for s in sems}

    cse = client.post(
        "/api/departments",
        json={"name": "Computer Science & Engineering", "code": "CSE", "status": "active"},
    ).json()
    ece = client.post(
        "/api/departments",
        json={"name": "Electronics & Communication Engineering", "code": "ECE", "status": "active"},
    ).json()
    test_dept = client.post(
        "/api/departments",
        json={"name": "Test Engineering", "code": "TEST", "status": "active"},
    ).json()
    csv_dept = client.post(
        "/api/departments",
        json={"name": "CSV Import Test", "code": "CSVTEST", "status": "active"},
    ).json()

    # Pre-create Semester 3 CSE batches & a TEST batch that must remain untouched
    existing_cse3a = client.post(
        "/api/batches",
        json={
            "name": "CSE-3A",
            "department_id": cse["id"],
            "academic_year_id": year_id,
            "semester_id": by_num[3]["id"],
            "section": "A",
            "student_count": 55,
            "status": "active",
        },
    ).json()
    client.post(
        "/api/batches",
        json={
            "name": "CSE-3B",
            "department_id": cse["id"],
            "academic_year_id": year_id,
            "semester_id": by_num[3]["id"],
            "section": "B",
            "student_count": 52,
            "status": "active",
        },
    )

    db = db_session_factory()
    try:
        ensure_semesters_for_academic_year(db, year_id)
        summary1 = seed_demo_batches(db)
        # CSE gets 14 new (Sems 1,2,4,5,6,7,8 x 2) + ECE gets 16 new (Sems 1..8 x 2) = 30
        assert summary1["before_total"] == 2
        assert summary1["created_count"] == 30
        assert summary1["after_total"] == 32
        assert set(summary1["skipped_test_departments"]) == {"TEST", "CSVTEST"}

        # Existing Semester 3 batch preserved with same ID & strength
        preserved = db.get(Batch, existing_cse3a["id"])
        assert preserved is not None
        assert preserved.semester_id == by_num[3]["id"]
        assert preserved.student_count == 55

        # No batches created for TEST / CSVTEST
        assert db.query(Batch).filter(Batch.department_id == test_dept["id"]).count() == 0
        assert db.query(Batch).filter(Batch.department_id == csv_dept["id"]).count() == 0

        # Idempotent second run creates 0 batches
        summary2 = seed_demo_batches(db)
        assert summary2["created_count"] == 0
        assert summary2["after_total"] == 32
    finally:
        db.close()

    # Admin filters & Student portal selection for Semesters 1, 5, and 8
    for sem_num in (1, 5, 8):
        admin_filtered = client.get(
            f"/api/batches?department_id={cse['id']}&semester_id={by_num[sem_num]['id']}"
        ).json()
        assert [b["name"] for b in admin_filtered] == [f"CSE-{sem_num}A", f"CSE-{sem_num}B"]

        stu_opts = anon_client.get(
            f"/api/student/options?department_id={cse['id']}&semester_id={by_num[sem_num]['id']}"
        ).json()
        assert [b["name"] for b in stu_opts["batches"]] == [f"CSE-{sem_num}A", f"CSE-{sem_num}B"]

        # Unscheduled semester batch returns clear non-published response (no error)
        first_batch_id = stu_opts["batches"][0]["id"]
        tt_resp = anon_client.get(f"/api/student/timetable?batch_id={first_batch_id}")
        assert tt_resp.status_code == 200
        assert tt_resp.json()["has_published_timetable"] is False

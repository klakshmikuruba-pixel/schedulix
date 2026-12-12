import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.security import hash_password
from app.database.session import Base, get_db
from app.main import app
from app.models import User


def test_file_backed_sqlite_persistence_across_restart(tmp_path: Path) -> None:
    """Verify data survives engine disposal & recreation on a persistent SQLite file."""
    db_file = tmp_path / "persistent_schedulix.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    def make_engine():
        eng = create_engine(db_url, connect_args={"check_same_thread": False})

        @event.listens_for(eng, "connect")
        def _fk(conn, _):
            cur = conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        return eng

    # Session 1: initialize schema, admin user, institutional records, and timetable
    eng1 = make_engine()
    Base.metadata.create_all(bind=eng1)
    Session1 = sessionmaker(autocommit=False, autoflush=False, bind=eng1)
    with Session1() as db:
        db.add(
            User(
                email="persist@schedulix.edu",
                full_name="Persist Admin",
                password_hash=hash_password("Persist#123"),
                role="admin",
                is_active=True,
            )
        )
        db.commit()

    def override_1():
        s = Session1()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_1
    with TestClient(app) as c1:
        tok = c1.post(
            "/api/auth/login",
            json={"email": "persist@schedulix.edu", "password": "Persist#123", "expected_role": "admin"},
        ).json()["access_token"]
        c1.headers.update({"Authorization": f"Bearer {tok}"})

        cfg = c1.get("/api/configuration").json()
        dept = c1.post(
            "/api/departments",
            json={"name": "Biotechnology", "code": "BIO", "status": "active"},
        ).json()
        batch = c1.post(
            "/api/batches",
            json={
                "name": "BIO-3A",
                "department_id": dept["id"],
                "academic_year_id": cfg["academic_year_id"],
                "semester_id": cfg["semester_id"],
                "section": "A",
                "student_count": 40,
                "status": "active",
            },
        ).json()
        subj = c1.post(
            "/api/subjects",
            json={
                "code": "BT301",
                "name": "Molecular Biology",
                "department_id": dept["id"],
                "semester_id": cfg["semester_id"],
                "semester_number": 3,
                "subject_type": "theory",
                "weekly_lecture_hours": 2,
                "weekly_laboratory_hours": 0,
                "required_room_type": "Classroom",
            },
        ).json()
        fac = c1.post(
            "/api/faculty",
            json={
                "name": "Dr. Kavya Rao",
                "email": "kavya@schedulix.edu",
                "department_id": dept["id"],
                "designation": "Professor",
                "max_weekly_workload": 16,
                "qualified_subject_ids": [subj["id"]],
            },
        ).json()
        room = c1.post(
            "/api/rooms",
            json={
                "name": "B-201",
                "building": "Bio Block",
                "room_type": "Classroom",
                "capacity": 60,
                "operational_status": "active",
            },
        ).json()
        gen = c1.post(
            "/api/scheduling/generate",
            json={"name": "Bio Persistent Timetable", "time_limit_seconds": 15},
        )
        assert gen.status_code == 201
        tt_id = gen.json()["timetable"]["id"]
        assert c1.post(f"/api/scheduling/timetables/{tt_id}/publish").status_code == 200
    app.dependency_overrides.clear()
    eng1.dispose()

    # Session 2: fresh engine on same SQLite file (simulating backend restart)
    eng2 = make_engine()
    Session2 = sessionmaker(autocommit=False, autoflush=False, bind=eng2)

    def override_2():
        s = Session2()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_2
    with TestClient(app) as c2:
        # Student can fetch published data after restart without login
        opts = c2.get("/api/student/options").json()
        assert any(d["code"] == "BIO" for d in opts["departments"])
        assert any(b["id"] == batch["id"] for b in opts["batches"])

        stu_tt = c2.get(f"/api/student/timetable?batch_id={batch['id']}").json()
        assert stu_tt["has_published_timetable"] is True
        assert len(stu_tt["sessions"]) == 2
        assert stu_tt["sessions"][0]["room_name"] == room["name"]
        assert stu_tt["sessions"][0]["faculty_name"] == fac["name"]

        # Admin still exists and sees persisted entities
        tok2 = c2.post(
            "/api/auth/login",
            json={"email": "persist@schedulix.edu", "password": "Persist#123", "expected_role": "admin"},
        ).json()["access_token"]
        c2.headers.update({"Authorization": f"Bearer {tok2}"})
        assert len(c2.get("/api/departments").json()) == 1
        assert len(c2.get("/api/scheduling/timetables").json()) == 1
    app.dependency_overrides.clear()
    eng2.dispose()


def test_end_to_end_three_portals_and_rbac(client: TestClient, anon_client: TestClient, db_session_factory) -> None:
    """
    Full E2E verification across Admin, Student (public), and Faculty portals,
    including RBAC enforcement, faculty request submission, constraint validation,
    approval, rejection, and timetable versioning.
    """
    # 1. Unauthenticated requests cannot access admin or faculty protected endpoints
    assert anon_client.get("/api/departments").status_code == 401
    assert anon_client.get("/api/faculty-portal/dashboard").status_code == 401
    assert anon_client.get("/api/admin/faculty-requests").status_code == 401

    # 2. Admin sets up department, batch, subject, 2 faculty (for swap), and 2 rooms
    cfg = client.get("/api/configuration").json()
    dept = client.post(
        "/api/departments",
        json={"name": "Information Science", "code": "ISE", "status": "active"},
    ).json()
    batch = client.post(
        "/api/batches",
        json={
            "name": "ISE-3A",
            "department_id": dept["id"],
            "academic_year_id": cfg["academic_year_id"],
            "semester_id": cfg["semester_id"],
            "section": "A",
            "student_count": 50,
            "status": "active",
        },
    ).json()
    subj = client.post(
        "/api/subjects",
        json={
            "code": "IS301",
            "name": "Operating Systems",
            "department_id": dept["id"],
            "semester_id": cfg["semester_id"],
            "semester_number": 3,
            "subject_type": "theory",
            "weekly_lecture_hours": 3,
            "weekly_laboratory_hours": 0,
            "required_room_type": "Classroom",
        },
    ).json()
    fac1 = client.post(
        "/api/faculty",
        json={
            "name": "Dr. Neha Kapoor",
            "email": "neha.kapoor@schedulix.edu",
            "department_id": dept["id"],
            "designation": "Professor",
            "max_weekly_workload": 18,
            "qualified_subject_ids": [subj["id"]],
        },
    ).json()
    fac2 = client.post(
        "/api/faculty",
        json={
            "name": "Prof. Arjun Nair",
            "email": "arjun.nair@schedulix.edu",
            "department_id": dept["id"],
            "designation": "Assistant Professor",
            "max_weekly_workload": 18,
            "qualified_subject_ids": [subj["id"]],
        },
    ).json()
    client.post(
        "/api/rooms",
        json={
            "name": "LH-301",
            "building": "Main Block",
            "room_type": "Classroom",
            "capacity": 65,
            "operational_status": "active",
        },
    )

    # Provision faculty login accounts and verify password is hashed in DB
    prov1 = client.post(
        f"/api/faculty/{fac1['id']}/account",
        json={"password": "FacultyPass#1", "is_active": True},
    )
    assert prov1.status_code == 200
    assert prov1.json()["has_account"] is True

    prov2 = client.post(
        f"/api/faculty/{fac2['id']}/account",
        json={"password": "FacultyPass#2", "is_active": True},
    )
    assert prov2.status_code == 200

    with db_session_factory() as db:
        u = db.query(User).filter(User.email == "neha.kapoor@schedulix.edu").first()
        assert u is not None
        assert u.password_hash != "FacultyPass#1"
        assert u.password_hash.startswith("pbkdf2_sha256$")

    # 3. Admin generates timetable (currently draft/validated — NOT yet published!)
    gen = client.post(
        "/api/scheduling/generate",
        json={"name": "ISE Fall 2026", "time_limit_seconds": 15},
    )
    assert gen.status_code == 201
    tt_id = gen.json()["timetable"]["id"]
    assert gen.json()["timetable"]["status"] == "validated"

    # 4. Student MUST NOT see unpublished timetable
    stu_before = anon_client.get(f"/api/student/timetable?batch_id={batch['id']}")
    assert stu_before.status_code == 200
    assert stu_before.json()["has_published_timetable"] is False
    assert stu_before.json()["sessions"] == []

    # 5. Admin publishes valid timetable
    pub = client.post(f"/api/scheduling/timetables/{tt_id}/publish")
    assert pub.status_code == 200
    assert pub.json()["status"] == "published"

    # 6. Student now sees published timetable without private faculty info
    stu_after = anon_client.get(f"/api/student/timetable?batch_id={batch['id']}")
    assert stu_after.status_code == 200
    stu_data = stu_after.json()
    assert stu_data["has_published_timetable"] is True
    assert len(stu_data["sessions"]) == 3
    for s in stu_data["sessions"]:
        assert "faculty_email" not in s
        assert "password_hash" not in s

    # 7. Faculty login & wrong password / wrong portal role checks
    bad_login = anon_client.post(
        "/api/auth/login",
        json={"email": "neha.kapoor@schedulix.edu", "password": "wrong", "expected_role": "faculty"},
    )
    assert bad_login.status_code == 401

    wrong_role = anon_client.post(
        "/api/auth/login",
        json={"email": "neha.kapoor@schedulix.edu", "password": "FacultyPass#1", "expected_role": "admin"},
    )
    assert wrong_role.status_code == 403

    # Log in as whichever faculty actually got assigned sessions in the generated timetable
    detail = client.get(f"/api/scheduling/timetables/{tt_id}").json()
    assigned_fac_id = detail["sessions"][0]["faculty_id"]
    assigned_email = fac1["email"] if assigned_fac_id == fac1["id"] else fac2["email"]
    assigned_pwd = "FacultyPass#1" if assigned_fac_id == fac1["id"] else "FacultyPass#2"
    other_fac_id = fac2["id"] if assigned_fac_id == fac1["id"] else fac1["id"]
    other_email = fac2["email"] if assigned_fac_id == fac1["id"] else fac1["email"]
    other_pwd = "FacultyPass#2" if assigned_fac_id == fac1["id"] else "FacultyPass#1"

    fac_login = anon_client.post(
        "/api/auth/login",
        json={"email": assigned_email, "password": assigned_pwd, "expected_role": "faculty"},
    )
    assert fac_login.status_code == 200
    fac_headers = {"Authorization": f"Bearer {fac_login.json()['access_token']}"}

    # Faculty RBAC: cannot access admin routes
    assert anon_client.get("/api/departments", headers=fac_headers).status_code == 403
    assert anon_client.get("/api/admin/faculty-requests", headers=fac_headers).status_code == 403

    # Faculty dashboard shows only their assigned sessions
    dash = anon_client.get("/api/faculty-portal/dashboard", headers=fac_headers).json()
    assert dash["faculty"]["id"] == assigned_fac_id
    assert len(dash["weekly_sessions"]) >= 1
    target_session = dash["weekly_sessions"][0]

    # Other faculty cannot submit a request against target_session (belongs to assigned_fac_id)
    other_login = anon_client.post(
        "/api/auth/login",
        json={"email": other_email, "password": other_pwd, "expected_role": "faculty"},
    )
    other_headers = {"Authorization": f"Bearer {other_login.json()['access_token']}"}
    spoof_req = anon_client.post(
        "/api/faculty-portal/requests",
        headers=other_headers,
        json={
            "request_type": "timetable_change",
            "session_id": target_session["id"],
            "requested_change": "Move my colleague's class",
            "reason": "Unauthorized test",
        },
    )
    assert spoof_req.status_code == 403

    # 8. Assigned faculty submits unavailability request for target_session
    req_create = anon_client.post(
        "/api/faculty-portal/requests",
        headers=fac_headers,
        json={
            "request_type": "leave_unavailability",
            "requested_date": "2026-12-21",
            "day_of_week": target_session["day_of_week"],
            "session_id": target_session["id"],
            "reason": "Attending national research symposium",
            "preferred_alternative": "Move to another day or assign replacement faculty",
        },
    )
    assert req_create.status_code == 201
    req_id = req_create.json()["id"]
    assert req_create.json()["status"] == "pending"

    # Also submit a second request to test rejection workflow
    req2 = anon_client.post(
        "/api/faculty-portal/requests",
        headers=fac_headers,
        json={
            "request_type": "timetable_change",
            "session_id": target_session["id"],
            "requested_change": "Move to 09:00",
            "reason": "Preference only",
        },
    )
    assert req2.status_code == 201
    req2_id = req2.json()["id"]

    # 9. Admin reviews request #1 and checks feasible alternatives
    admin_list = client.get("/api/admin/faculty-requests?status=pending").json()
    assert any(r["id"] == req_id for r in admin_list)

    req_detail = client.get(f"/api/admin/faculty-requests/{req_id}").json()
    alts = req_detail["feasible_alternatives"]
    assert len(alts) >= 1

    # Admin cannot approve keeping same unavailable faculty on same day
    bad_approve = client.post(
        f"/api/admin/faculty-requests/{req_id}/decide",
        json={
            "decision": "approve",
            "admin_remarks": "Invalid unchanged test",
            "target_day": target_session["day_of_week"],
            "target_start_time": target_session["start_time"],
            "target_room_id": target_session["room_id"],
            "target_faculty_id": assigned_fac_id,
        },
    )
    assert bad_approve.status_code == 422

    # Admin approves with valid feasible alternative
    chosen = alts[0]
    good_approve = client.post(
        f"/api/admin/faculty-requests/{req_id}/decide",
        json={
            "decision": "approve",
            "admin_remarks": "Approved and reassigned cleanly.",
            "target_day": chosen["day_of_week"],
            "target_start_time": chosen["start_time"],
            "target_room_id": chosen["room_id"],
            "target_faculty_id": chosen["faculty_id"],
        },
    )
    assert good_approve.status_code == 200
    assert good_approve.json()["status"] == "approved"

    # Repeated approval must be rejected (409 Conflict)
    dup_approve = client.post(
        f"/api/admin/faculty-requests/{req_id}/decide",
        json={
            "decision": "approve",
            "admin_remarks": "Duplicate",
            "target_day": chosen["day_of_week"],
            "target_start_time": chosen["start_time"],
            "target_room_id": chosen["room_id"],
            "target_faculty_id": chosen["faculty_id"],
        },
    )
    assert dup_approve.status_code == 409

    # Admin rejects request #2 with remarks (timetable unchanged)
    reject_res = client.post(
        f"/api/admin/faculty-requests/{req2_id}/decide",
        json={"decision": "reject", "admin_remarks": "Slot conflicts with lab schedule."},
    )
    assert reject_res.status_code == 200
    assert reject_res.json()["status"] == "rejected"

    # Faculty sees updated statuses and remarks
    my_reqs = anon_client.get("/api/faculty-portal/requests", headers=fac_headers).json()
    by_id = {r["id"]: r for r in my_reqs}
    assert by_id[req_id]["status"] == "approved"
    assert by_id[req_id]["admin_remarks"] == "Approved and reassigned cleanly."
    assert by_id[req2_id]["status"] == "rejected"
    assert by_id[req2_id]["admin_remarks"] == "Slot conflicts with lab schedule."

    # Student sees updated published timetable version with validated change
    stu_updated = anon_client.get(f"/api/student/timetable?batch_id={batch['id']}").json()
    assert stu_updated["has_published_timetable"] is True
    assert stu_updated["timetable_version"] >= 2
    assert any(
        s["id"] == target_session["id"]
        and s["day_of_week"] == chosen["day_of_week"]
        and s["start_time"] == chosen["start_time"]
        for s in stu_updated["sessions"]
    )


def test_production_requires_secure_auth_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify APP_ENV=production rejects default, empty, or short AUTH_SECRET_KEY values."""
    from pydantic import ValidationError
    from app.core.config import DEFAULT_DEV_AUTH_SECRET_KEY, Settings

    monkeypatch.setenv("APP_ENV", "production")

    # Missing / default dev secret must be rejected
    monkeypatch.delenv("AUTH_SECRET_KEY", raising=False)
    with pytest.raises(ValidationError, match="AUTH_SECRET_KEY"):
        Settings(_env_file=None)

    # Explicit default dev secret must be rejected
    monkeypatch.setenv("AUTH_SECRET_KEY", DEFAULT_DEV_AUTH_SECRET_KEY)
    with pytest.raises(ValidationError, match="AUTH_SECRET_KEY"):
        Settings(_env_file=None)

    # Blank or short secret must be rejected
    monkeypatch.setenv("AUTH_SECRET_KEY", "short-secret")
    with pytest.raises(ValidationError, match="AUTH_SECRET_KEY"):
        Settings(_env_file=None)

    # Strong production secret (>= 32 chars) must succeed
    strong_secret = "a-very-strong-production-secret-key-with-sufficient-length"
    monkeypatch.setenv("AUTH_SECRET_KEY", strong_secret)
    prod_settings = Settings(_env_file=None)
    assert prod_settings.auth_secret_key == strong_secret

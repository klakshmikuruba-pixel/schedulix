from fastapi.testclient import TestClient

from app.models import AuditLog, Faculty, FacultyRequest, TimetableSession, User


def test_faculty_deactivation_reactivation_token_rejection_and_safe_deletion(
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

    # Create Faculty A (will be assigned sessions/requests + login, deactivated, reactivated, delete blocked)
    fac_a = client.post(
        "/api/faculty",
        json={
            "name": "Dr. Anita Lifecycle",
            "email": "anita.life@schedulix.edu",
            "department_id": dept["id"],
            "designation": "Professor",
            "qualified_subject_ids": [subj["id"]],
        },
    ).json()
    assert fac_a["can_delete"] is True
    assert (
        client.post(
            f"/api/faculty/{fac_a['id']}/account",
            json={"password": "AnitaPass#123", "is_active": True},
        ).status_code
        == 200
    )

    # Generate and publish a timetable assigning Faculty A
    tt = client.post(
        "/api/scheduling/generate",
        json={"name": "Lifecycle TT", "academic_year_id": year_id, "semester_id": sem_id, "time_limit_seconds": 10},
    ).json()["timetable"]
    assert client.post(f"/api/scheduling/timetables/{tt['id']}/publish").status_code == 200

    # Faculty A logs in and submits a request
    login_a = anon_client.post(
        "/api/auth/login",
        json={"email": "anita.life@schedulix.edu", "password": "AnitaPass#123", "expected_role": "faculty"},
    )
    assert login_a.status_code == 200
    existing_token_headers = {"Authorization": f"Bearer {login_a.json()['access_token']}"}

    req_res = anon_client.post(
        "/api/faculty-portal/requests",
        headers=existing_token_headers,
        json={"request_type": "leave_unavailability", "day_of_week": "Monday", "reason": "Conference"},
    )
    assert req_res.status_code == 201

    # Faculty cannot deactivate, reactivate, or delete themselves
    assert anon_client.post(f"/api/faculty/{fac_a['id']}/deactivate", headers=existing_token_headers).status_code == 403
    assert anon_client.post(f"/api/faculty/{fac_a['id']}/reactivate", headers=existing_token_headers).status_code == 403
    assert anon_client.delete(f"/api/faculty/{fac_a['id']}", headers=existing_token_headers).status_code == 403
    assert anon_client.post(f"/api/faculty/{fac_a['id']}/deactivate").status_code == 401

    # Snapshot password hash before deactivation
    db = db_session_factory()
    try:
        hash_before = db.query(User).filter(User.faculty_id == fac_a["id"]).one().password_hash
        sessions_before = db.query(TimetableSession).filter(TimetableSession.faculty_id == fac_a["id"]).count()
        requests_before = db.query(FacultyRequest).filter(FacultyRequest.faculty_id == fac_a["id"]).count()
        assert sessions_before == 2
        assert requests_before == 1
    finally:
        db.close()

    # 1. Admin deactivates Faculty A
    deact_res = client.post(f"/api/faculty/{fac_a['id']}/deactivate")
    assert deact_res.status_code == 200
    assert deact_res.json()["status"] == "inactive"
    assert deact_res.json()["has_account"] is True
    assert deact_res.json()["can_delete"] is False

    # 2. Deactivated faculty cannot log in AND existing token is rejected immediately
    assert (
        anon_client.post(
            "/api/auth/login",
            json={"email": "anita.life@schedulix.edu", "password": "AnitaPass#123", "expected_role": "faculty"},
        ).status_code
        == 401
    )
    assert anon_client.get("/api/auth/me", headers=existing_token_headers).status_code == 401
    assert anon_client.get("/api/faculty-portal/dashboard", headers=existing_token_headers).status_code == 401

    # Hidden from active faculty list while preserved in history
    active_list = client.get("/api/faculty?status=active").json()
    assert all(f["id"] != fac_a["id"] for f in active_list)

    # Password hash & historical sessions/requests preserved
    db = db_session_factory()
    try:
        user_row = db.query(User).filter(User.faculty_id == fac_a["id"]).one()
        assert user_row.password_hash == hash_before
        assert db.query(TimetableSession).filter(TimetableSession.faculty_id == fac_a["id"]).count() == sessions_before
        assert db.query(FacultyRequest).filter(FacultyRequest.faculty_id == fac_a["id"]).count() == requests_before
    finally:
        db.close()

    # 3 & 4. Admin reactivates Faculty A -> existing credentials work again & history stays intact
    react_res = client.post(f"/api/faculty/{fac_a['id']}/reactivate")
    assert react_res.status_code == 200
    assert react_res.json()["status"] == "active"

    relogin = anon_client.post(
        "/api/auth/login",
        json={"email": "anita.life@schedulix.edu", "password": "AnitaPass#123", "expected_role": "faculty"},
    )
    assert relogin.status_code == 200
    new_headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    dash = anon_client.get("/api/faculty-portal/dashboard", headers=new_headers).json()
    assert len(dash["weekly_sessions"]) == sessions_before
    assert dash["request_summary"]["total"] == 1

    # 6. Faculty with historical records cannot be permanently deleted
    fac_detail = client.get(f"/api/faculty/{fac_a['id']}").json()
    assert fac_detail["can_delete"] is False
    assert "Deactivate" in (fac_detail["delete_block_reason"] or "")

    blocked_del = client.delete(f"/api/faculty/{fac_a['id']}")
    assert blocked_del.status_code == 409
    assert "Deactivate" in blocked_del.json()["error"]["message"]

    # 7. Unused faculty without dependencies (even with unused login) CAN be deleted safely
    fac_unused = client.post(
        "/api/faculty",
        json={
            "name": "Unused Temporary Faculty",
            "email": "unused.temp@schedulix.edu",
            "department_id": dept["id"],
            "designation": "Lecturer",
            "account_password": "TempPass#123",
            "status": "active",
        },
    ).json()
    assert fac_unused["can_delete"] is True
    del_ok = client.delete(f"/api/faculty/{fac_unused['id']}")
    assert del_ok.status_code == 200
    assert del_ok.json()["deleted"] is True
    assert client.get(f"/api/faculty/{fac_unused['id']}").status_code == 404

    db = db_session_factory()
    try:
        assert db.query(User).filter(User.email == "unused.temp@schedulix.edu").first() is None
        actions = {
            row.action
            for row in db.query(AuditLog)
            .filter(AuditLog.entity_type == "faculty", AuditLog.entity_id == str(fac_a["id"]))
            .all()
        }
        assert {"deactivate", "reactivate"}.issubset(actions)
    finally:
        db.close()

    # 8. Admin login still works cleanly
    admin_relogin = anon_client.post(
        "/api/auth/login",
        json={"email": "admin@schedulix.edu", "password": "TestAdmin#123", "expected_role": "admin"},
    )
    assert admin_relogin.status_code == 200

from fastapi.testclient import TestClient

from app.models import AcademicYear, Semester
from app.services.audit_service import ensure_semesters_for_academic_year


def test_all_eight_semesters_seeded_idempotently(client: TestClient) -> None:
    cfg_res = client.get("/api/configuration")
    assert cfg_res.status_code == 200
    year_id = cfg_res.json()["academic_year_id"]

    sems_res = client.get(f"/api/semesters?academic_year_id={year_id}")
    assert sems_res.status_code == 200
    sems = sems_res.json()
    assert len(sems) == 8
    assert [s["semester_number"] for s in sems] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert next(s for s in sems if s["semester_number"] == 3)["name"] == "3rd Semester – Odd"
    assert next(s for s in sems if s["semester_number"] == 3)["is_current"] is False

    # Running idempotent seed endpoint twice must not create duplicates
    seed_1 = client.post(f"/api/academic-years/{year_id}/seed-semesters")
    assert seed_1.status_code == 200
    assert len(seed_1.json()) == 8

    seed_2 = client.post(f"/api/academic-years/{year_id}/seed-semesters")
    assert seed_2.status_code == 200
    assert len(seed_2.json()) == 8

    sems_after = client.get(f"/api/semesters?academic_year_id={year_id}").json()
    assert len(sems_after) == 8


def test_existing_semester_3_retains_id_and_record(db_session_factory) -> None:
    db = db_session_factory()
    try:
        year = AcademicYear(name="2026-2027", is_current=True)
        db.add(year)
        db.flush()

        # Pre-seed only Semester 3 with id=1 as 3rd Semester – Odd and is_current=False
        sem3 = Semester(
            id=1,
            academic_year_id=year.id,
            name="3rd Semester – Odd",
            semester_number=3,
            is_current=False,
            status="active",
        )
        db.add(sem3)
        db.commit()

        # Run seed twice
        first = ensure_semesters_for_academic_year(db, year.id)
        db.commit()
        second = ensure_semesters_for_academic_year(db, year.id)
        db.commit()

        assert len(first) == 8
        assert len(second) == 8
        assert [s.semester_number for s in second] == [1, 2, 3, 4, 5, 6, 7, 8]

        preserved_sem3 = next(s for s in second if s.semester_number == 3)
        assert preserved_sem3.id == 1
        assert preserved_sem3.name == "3rd Semester – Odd"
        assert preserved_sem3.is_current is False

        # Non-sequential IDs (Sem 1 gets id != 1)
        sem1 = next(s for s in second if s.semester_number == 1)
        assert sem1.id != 1
    finally:
        db.close()


def test_semesters_5_and_7_crud_filtering_student_portal_and_scheduling(
    client: TestClient, anon_client: TestClient
) -> None:
    cfg = client.get("/api/configuration").json()
    year_id = cfg["academic_year_id"]
    sems = client.get(f"/api/semesters?academic_year_id={year_id}").json()
    by_num = {s["semester_number"]: s for s in sems}

    # Create department
    dept = client.post(
        "/api/departments",
        json={"name": "Computer Science", "code": "CSE", "status": "active"},
    )
    assert dept.status_code == 201
    dept_id = dept.json()["id"]

    # Create Batch for Semester 5
    b5_res = client.post(
        "/api/batches",
        json={
            "name": "CSE-5A",
            "department_id": dept_id,
            "academic_year_id": year_id,
            "semester_id": by_num[5]["id"],
            "section": "A",
            "student_count": 50,
            "status": "active",
        },
    )
    assert b5_res.status_code == 201
    b5 = b5_res.json()
    assert b5["semester_id"] == by_num[5]["id"]
    assert b5["semester_number"] == 5

    # Create Batch for Semester 1 (ensuring id != semester_number scenarios work)
    b1_res = client.post(
        "/api/batches",
        json={
            "name": "CSE-1A",
            "department_id": dept_id,
            "academic_year_id": year_id,
            "semester_id": by_num[1]["id"],
            "section": "A",
            "student_count": 60,
            "status": "active",
        },
    )
    assert b1_res.status_code == 201

    # Create Subject for Semester 5 and Subject for Semester 7
    s5_res = client.post(
        "/api/subjects",
        json={
            "code": "CS501",
            "name": "Operating Systems",
            "department_id": dept_id,
            "semester_id": by_num[5]["id"],
            "subject_type": "theory",
            "weekly_lecture_hours": 3,
            "weekly_laboratory_hours": 0,
            "required_room_type": "Classroom",
        },
    )
    assert s5_res.status_code == 201
    s5 = s5_res.json()
    assert s5["semester_id"] == by_num[5]["id"]
    assert s5["semester_number"] == 5
    assert s5["semester_name"] == by_num[5]["name"]

    s7_res = client.post(
        "/api/subjects",
        json={
            "code": "CS701",
            "name": "Distributed Systems",
            "department_id": dept_id,
            "semester_id": by_num[7]["id"],
            "subject_type": "theory",
            "weekly_lecture_hours": 3,
            "weekly_laboratory_hours": 0,
            "required_room_type": "Classroom",
        },
    )
    assert s7_res.status_code == 201
    s7 = s7_res.json()
    assert s7["semester_id"] == by_num[7]["id"]
    assert s7["semester_number"] == 7

    # Filtering by semester_id must return only matching batch / subject
    filtered_batches = client.get(f"/api/batches?semester_id={by_num[5]['id']}").json()
    assert [b["name"] for b in filtered_batches] == ["CSE-5A"]

    filtered_subjects_7 = client.get(f"/api/subjects?semester_id={by_num[7]['id']}").json()
    assert [s["code"] for s in filtered_subjects_7] == ["CS701"]

    # Student portal options must return all 8 semesters dynamically
    stu_opts = anon_client.get("/api/student/options")
    assert stu_opts.status_code == 200
    opts_json = stu_opts.json()
    assert [s["semester_number"] for s in opts_json["semesters"]] == [1, 2, 3, 4, 5, 6, 7, 8]

    stu_sem5_batches = anon_client.get(
        f"/api/student/options?department_id={dept_id}&semester_id={by_num[5]['id']}"
    ).json()
    assert [b["name"] for b in stu_sem5_batches["batches"]] == ["CSE-5A"]

    # Configure Faculty & Room so Semester 5 batch can be scheduled via CP-SAT
    fac_res = client.post(
        "/api/faculty",
        json={
            "name": "Prof. Sem Five",
            "email": "sem5@schedulix.edu",
            "department_id": dept_id,
            "designation": "Associate Professor",
            "max_weekly_workload": 16,
            "qualified_subject_ids": [s5["id"]],
        },
    )
    assert fac_res.status_code == 201

    room_res = client.post(
        "/api/rooms",
        json={
            "name": "LH-501",
            "building": "Academic Block A",
            "room_type": "Classroom",
            "capacity": 70,
            "operational_status": "active",
        },
    )
    assert room_res.status_code == 201

    gen_res = client.post(
        "/api/scheduling/generate",
        json={
            "name": "Sem 5 Timetable",
            "academic_year_id": year_id,
            "semester_id": by_num[5]["id"],
            "time_limit_seconds": 15,
        },
    )
    assert gen_res.status_code == 201, gen_res.text
    tt = gen_res.json()["timetable"]
    assert tt["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert tt["scheduled_sessions_count"] == 3
    assert tt["validation_summary"]["is_valid"] is True

    # Student portal sees nothing before publish, then sees Sem 5 sessions after publish
    before_pub = anon_client.get(f"/api/student/timetable?batch_id={b5['id']}").json()
    assert before_pub["has_published_timetable"] is False

    pub_res = client.post(f"/api/scheduling/timetables/{tt['id']}/publish")
    assert pub_res.status_code == 200

    after_pub = anon_client.get(f"/api/student/timetable?batch_id={b5['id']}").json()
    assert after_pub["has_published_timetable"] is True
    assert len(after_pub["sessions"]) == 3
    assert all(sess["subject_code"] == "CS501" for sess in after_pub["sessions"])

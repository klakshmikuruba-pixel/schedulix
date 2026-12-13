from fastapi.testclient import TestClient

from app.models import (
    Batch,
    Department,
    Faculty,
    FacultySubjectQualification,
    Semester,
    Subject,
)
from app.scheduling.requirements import generate_session_requirements
from app.services.audit_service import get_or_create_active_config
from scripts.seed_full_curriculum_demo import seed_full_curriculum_demo
from tests.test_scheduling import _seed_sample_via_api


def test_full_curriculum_seeder_idempotency_and_readiness(client: TestClient, db_session_factory) -> None:
    # Seed baseline departments, rooms, and Sem 3 core data first
    _seed_sample_via_api(client)

    with db_session_factory() as db_session:
        # First curriculum seed adds Semesters 1-2 & 4-8 while preserving Sem 3 records
        first = seed_full_curriculum_demo(db_session)
        assert first.batches_created == 42
        assert first.batches_preserved == 6
        assert first.subjects_created == 84
        assert first.subjects_preserved == 12
        assert first.faculty_created == 24
        assert first.faculty_preserved == 12
        assert first.qualifications_created == 168
        assert first.qualifications_preserved == 24

        # Second curriculum seed must create 0 new rows (strict idempotency)
        second = seed_full_curriculum_demo(db_session)
        assert second.batches_created == 0
        assert second.subjects_created == 0
        assert second.faculty_created == 0
        assert second.availability_created == 0
        assert second.qualifications_created == 0

        assert db_session.query(Batch).filter(Batch.status == "active").count() == 48
        assert db_session.query(Subject).count() == 96
        assert db_session.query(Faculty).filter(Faculty.status == "active").count() == 36
        assert db_session.query(FacultySubjectQualification).count() == 192

        # All 24 (department, semester) pairs produce nonzero requirements & zero readiness diagnostics
        cfg = get_or_create_active_config(db_session)
        depts = (
            db_session.query(Department)
            .filter(Department.code.in_(["CSE", "ECE", "ME"]))
            .order_by(Department.id.asc())
            .all()
        )
        sems = (
            db_session.query(Semester)
            .filter(
                Semester.academic_year_id == cfg.academic_year_id,
                Semester.semester_number.between(1, 8),
            )
            .order_by(Semester.semester_number.asc())
            .all()
        )
        assert len(depts) == 3
        assert len(sems) == 8

        for dept in depts:
            for sem in sems:
                reqs, batches, _, _, _, diags = generate_session_requirements(
                    db_session,
                    cfg,
                    academic_year_id=cfg.academic_year_id,
                    semester_id=sem.id,
                    department_id=dept.id,
                )
                assert len(batches) == 2
                assert len(reqs) >= 26
                assert diags == []


def test_cpsat_generates_valid_timetables_across_all_8_semesters(
    client: TestClient, db_session_factory
) -> None:
    _seed_sample_via_api(client)
    with db_session_factory() as db_session:
        seed_full_curriculum_demo(db_session)

    sems = client.get("/api/semesters").json()
    sem_by_num = {s["semester_number"]: s for s in sems}

    # Test generating multi-department timetables for representative and all 8 semesters
    for sem_num in range(1, 9):
        sem = sem_by_num[sem_num]
        gen = client.post(
            "/api/scheduling/generate",
            json={
                "name": f"All-Depts Semester {sem_num} Test",
                "academic_year_id": sem["academic_year_id"],
                "semester_id": sem["id"],
                "time_limit_seconds": 15,
            },
        )
        assert gen.status_code == 201, gen.text
        tt = gen.json()["timetable"]
        assert tt["solver_status"] in ("OPTIMAL", "FEASIBLE")
        assert tt["status"] == "validated"
        assert tt["required_sessions_count"] == 82
        assert tt["scheduled_sessions_count"] == 82
        assert tt["unscheduled_sessions_count"] == 0
        assert tt["validation_summary"]["is_valid"] is True
        assert tt["validation_summary"]["hard_constraint_violations"] == 0

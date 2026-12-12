from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.session import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _seed_sample_via_api(client: TestClient) -> None:
    assert client.get("/api/configuration").status_code == 200
    sample_dir = Path(__file__).resolve().parents[2] / "sample_data"
    for entity, fname in [
        ("departments", "departments.csv"),
        ("rooms", "rooms.csv"),
        ("batches", "batches.csv"),
        ("subjects", "subjects.csv"),
        ("faculty", "faculty.csv"),
        ("faculty_availability", "faculty_availability.csv"),
    ]:
        raw = (sample_dir / fname).read_bytes()
        prev = client.post(
            "/api/import/preview",
            data={"entity_type": entity},
            files={"file": (fname, raw, "text/csv")},
        )
        assert prev.status_code == 200, prev.text
        conf = client.post("/api/import/confirm", json={"preview_id": prev.json()["preview_id"]})
        assert conf.status_code == 200, conf.text


def test_cpsat_generates_valid_timetable_from_sample_data(client: TestClient) -> None:
    _seed_sample_via_api(client)

    gen = client.post(
        "/api/scheduling/generate",
        json={"name": "Sample Fall 2026 Timetable", "time_limit_seconds": 15},
    )
    assert gen.status_code == 201, gen.text
    payload = gen.json()
    tt = payload["timetable"]
    assert tt["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert tt["status"] == "validated"
    assert tt["required_sessions_count"] > 0
    assert tt["scheduled_sessions_count"] == tt["required_sessions_count"]
    assert tt["unscheduled_sessions_count"] == 0
    assert tt["validation_summary"]["is_valid"] is True
    assert tt["validation_summary"]["hard_constraint_violations"] == 0
    assert tt["quality_score"] > 0

    # Check detail sessions & consecutive labs
    detail = client.get(f"/api/scheduling/timetables/{tt['id']}").json()
    sessions = detail["sessions"]
    assert len(sessions) == tt["scheduled_sessions_count"]

    labs = [s for s in sessions if s["session_type"] == "laboratory"]
    assert len(labs) > 0
    for lab in labs:
        assert lab["slot_span"] == 2
        assert lab["duration_minutes"] == 120
        # Must not cross lunch break 13:00-14:00
        assert not (lab["start_time"] < "14:00" and lab["end_time"] > "13:00")

    # Publish validated timetable
    pub = client.post(f"/api/scheduling/timetables/{tt['id']}/publish")
    assert pub.status_code == 200
    assert pub.json()["status"] == "published"

    # Version history recorded
    versions = client.get(f"/api/scheduling/timetables/{tt['id']}/versions")
    assert versions.status_code == 200
    assert len(versions.json()) >= 2


def test_cpsat_handles_infeasible_dataset_with_diagnostics(client: TestClient) -> None:
    cfg = client.get("/api/configuration").json()
    dept = client.post(
        "/api/departments",
        json={"name": "Physics", "code": "PHY", "status": "active"},
    ).json()
    client.post(
        "/api/batches",
        json={
            "name": "PHY-1A",
            "department_id": dept["id"],
            "academic_year_id": cfg["academic_year_id"],
            "semester_id": cfg["semester_id"],
            "section": "A",
            "student_count": 80,
            "status": "active",
        },
    )
    client.post(
        "/api/subjects",
        json={
            "code": "PH101",
            "name": "Quantum Mechanics",
            "department_id": dept["id"],
            "semester_id": cfg["semester_id"],
            "semester_number": 3,
            "subject_type": "theory",
            "weekly_lecture_hours": 3,
            "weekly_laboratory_hours": 0,
            "required_room_type": "Classroom",
        },
    )
    # Create only a tiny room (capacity 20 < 80) and no qualified faculty
    client.post(
        "/api/rooms",
        json={
            "name": "SmallRoom",
            "building": "B1",
            "room_type": "Classroom",
            "capacity": 20,
            "operational_status": "active",
        },
    )

    gen = client.post("/api/scheduling/generate", json={"name": "Infeasible Test", "time_limit_seconds": 10})
    assert gen.status_code == 201
    tt = gen.json()["timetable"]
    assert tt["solver_status"] == "INFEASIBLE"
    assert tt["scheduled_sessions_count"] == 0
    assert tt["status"] == "draft"
    assert len(tt["diagnostics"]) > 0

    # Publishing infeasible timetable must be rejected
    pub = client.post(f"/api/scheduling/timetables/{tt['id']}/publish")
    assert pub.status_code == 422

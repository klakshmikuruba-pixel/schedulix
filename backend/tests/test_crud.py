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


def test_institutional_crud_and_integrity(client: TestClient) -> None:
    # Configuration auto-initializes academic year & semester
    cfg_res = client.get("/api/configuration")
    assert cfg_res.status_code == 200
    cfg = cfg_res.json()
    year_id = cfg["academic_year_id"]
    sem_id = cfg["semester_id"]
    assert year_id is not None and sem_id is not None

    # Create department
    dept_res = client.post(
        "/api/departments",
        json={"name": "Computer Science", "code": "CSE", "description": "CS Dept", "status": "active"},
    )
    assert dept_res.status_code == 201
    dept_id = dept_res.json()["id"]

    # Duplicate department code rejected
    dup_dept = client.post(
        "/api/departments",
        json={"name": "CS Duplicate", "code": "CSE", "status": "active"},
    )
    assert dup_dept.status_code == 409

    # Create batch
    batch_res = client.post(
        "/api/batches",
        json={
            "name": "CSE-3A",
            "department_id": dept_id,
            "academic_year_id": year_id,
            "semester_id": sem_id,
            "section": "A",
            "student_count": 55,
            "status": "active",
        },
    )
    assert batch_res.status_code == 201
    batch_id = batch_res.json()["id"]

    # Create subject
    subj_res = client.post(
        "/api/subjects",
        json={
            "code": "CS301",
            "name": "Data Structures",
            "department_id": dept_id,
            "semester_id": sem_id,
            "semester_number": 3,
            "subject_type": "theory_and_lab",
            "weekly_lecture_hours": 3,
            "weekly_laboratory_hours": 2,
            "required_room_type": "Classroom",
            "required_lab_room_type": "Computer Laboratory",
            "equipment_requirements": ["Projector"],
        },
    )
    assert subj_res.status_code == 201
    subj_id = subj_res.json()["id"]

    # Create faculty qualified for subject
    fac_res = client.post(
        "/api/faculty",
        json={
            "name": "Dr. Anita Sharma",
            "email": "anita@schedulix.edu",
            "department_id": dept_id,
            "designation": "Professor",
            "max_weekly_workload": 16,
            "unavailable_days": ["Friday"],
            "qualified_subject_ids": [subj_id],
            "availability_windows": [
                {"day_of_week": "Monday", "start_time": "09:00", "end_time": "17:00", "is_available": True}
            ],
        },
    )
    assert fac_res.status_code == 201
    fac_data = fac_res.json()
    assert fac_data["qualified_subject_ids"] == [subj_id]

    # Create room
    room_res = client.post(
        "/api/rooms",
        json={
            "name": "LH-101",
            "building": "Academic Block A",
            "room_type": "Classroom",
            "capacity": 65,
            "equipment": ["Projector", "Smart Board"],
            "operational_status": "active",
        },
    )
    assert room_res.status_code == 201
    room_id = room_res.json()["id"]

    # Department deletion must be blocked while children exist
    del_dept = client.delete(f"/api/departments/{dept_id}")
    assert del_dept.status_code == 409
    assert "Cannot delete department" in del_dept.json()["error"]["message"]

    # Update & delete room
    upd_room = client.put(f"/api/rooms/{room_id}", json={"capacity": 70})
    assert upd_room.status_code == 200
    assert upd_room.json()["capacity"] == 70
    assert client.delete(f"/api/rooms/{room_id}").status_code == 200

    # Clean up remaining entities in order
    assert client.delete(f"/api/faculty/{fac_data['id']}").status_code == 200
    assert client.delete(f"/api/subjects/{subj_id}").status_code == 200
    assert client.delete(f"/api/batches/{batch_id}").status_code == 200
    assert client.delete(f"/api/departments/{dept_id}").status_code == 200

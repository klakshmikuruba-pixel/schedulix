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


def _setup_generated_timetable(client: TestClient) -> dict:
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
        assert prev.status_code == 200
        client.post("/api/import/confirm", json={"preview_id": prev.json()["preview_id"]})

    gen = client.post(
        "/api/scheduling/generate",
        json={"name": "Edit Test Timetable", "time_limit_seconds": 20},
    )
    assert gen.status_code == 201
    tt_id = gen.json()["timetable"]["id"]
    return client.get(f"/api/scheduling/timetables/{tt_id}").json()


def test_multi_view_consistency_and_manual_edit_validation(client: TestClient) -> None:
    detail = _setup_generated_timetable(client)
    tt_id = detail["id"]
    sessions = detail["sessions"]
    assert len(sessions) > 0

    first = sessions[0]
    # Batch, Faculty, and Room views all contain `first`
    batch_tt = client.get(f"/api/timetable/batch/{first['batch_id']}?timetable_id={tt_id}").json()
    fac_tt = client.get(f"/api/timetable/faculty/{first['faculty_id']}?timetable_id={tt_id}").json()
    room_tt = client.get(f"/api/timetable/room/{first['room_id']}?timetable_id={tt_id}").json()

    assert any(s["id"] == first["id"] for s in batch_tt["sessions"])
    assert any(s["id"] == first["id"] for s in fac_tt["sessions"])
    assert any(s["id"] == first["id"] for s in room_tt["sessions"])

    # Attempt invalid edit: double-book another session onto `first`'s faculty/time/day
    other = next(
        s for s in sessions if s["id"] != first["id"] and s["session_type"] == "lecture"
    )
    bad_edit = client.put(
        f"/api/timetable/sessions/{other['id']}",
        json={
            "day_of_week": first["day_of_week"],
            "start_time": first["start_time"],
            "faculty_id": first["faculty_id"],
            "room_id": first["room_id"],
        },
    )
    assert bad_edit.status_code == 409
    err = bad_edit.json()["error"]
    assert len(err["details"]["conflicts"]) >= 1
    assert "alternatives" in err["details"]

    # Attempt invalid lab move across lunch break (12:00 start for 2-slot lab)
    lab = next(s for s in sessions if s["session_type"] == "laboratory")
    bad_lab = client.put(
        f"/api/timetable/sessions/{lab['id']}",
        json={"day_of_week": "Monday", "start_time": "12:00"},
    )
    assert bad_lab.status_code == 409

    # Valid edit using backend-suggested alternative
    alts_res = client.get(f"/api/timetable/sessions/{other['id']}/alternatives")
    assert alts_res.status_code == 200
    alts = alts_res.json()["alternatives"]
    assert len(alts) > 0
    alt = alts[0]
    good_edit = client.put(
        f"/api/timetable/sessions/{other['id']}",
        json={
            "day_of_week": alt["day_of_week"],
            "start_time": alt["start_time"],
            "room_id": alt["room_id"],
            "faculty_id": alt["faculty_id"],
        },
    )
    assert good_edit.status_code == 200
    assert good_edit.json()["validation"]["is_valid"] is True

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


def test_csv_templates_and_sample_import(client: TestClient) -> None:
    tpl_list = client.get("/api/import/templates")
    assert tpl_list.status_code == 200
    entities = [t["entity_type"] for t in tpl_list.json()["templates"]]
    assert set(entities) == {
        "departments",
        "rooms",
        "batches",
        "subjects",
        "faculty",
        "faculty_availability",
    }

    tpl_csv = client.get("/api/import/templates/departments")
    assert tpl_csv.status_code == 200
    assert "code,name,description,status" in tpl_csv.text

    # Initialize defaults
    assert client.get("/api/configuration").status_code == 200

    sample_dir = Path(__file__).resolve().parents[2] / "sample_data"
    order = [
        ("departments", "departments.csv"),
        ("rooms", "rooms.csv"),
        ("batches", "batches.csv"),
        ("subjects", "subjects.csv"),
        ("faculty", "faculty.csv"),
        ("faculty_availability", "faculty_availability.csv"),
    ]
    for entity, fname in order:
        raw = (sample_dir / fname).read_bytes()
        prev = client.post(
            "/api/import/preview",
            data={"entity_type": entity},
            files={"file": (fname, raw, "text/csv")},
        )
        assert prev.status_code == 200, prev.text
        pdata = prev.json()
        assert pdata["invalid_count"] == 0, f"{entity} errors: {pdata['invalid_rows']}"
        assert pdata["valid_count"] > 0

        conf = client.post("/api/import/confirm", json={"preview_id": pdata["preview_id"]})
        assert conf.status_code == 200
        assert conf.json()["imported_count"] == pdata["valid_count"]

    assert len(client.get("/api/departments").json()) == 3
    assert len(client.get("/api/rooms").json()) == 9
    assert len(client.get("/api/batches").json()) == 6
    assert len(client.get("/api/subjects").json()) == 12
    assert len(client.get("/api/faculty").json()) == 12


def test_csv_validation_rejects_bad_rows_and_duplicates(client: TestClient) -> None:
    bad_csv = (
        "code,name,description,status\n"
        "CSE,Computer Science,Valid dept,active\n"
        "CSE,Duplicate Code,Should fail,active\n"
        ",Missing Code,Should fail,active\n"
        "ECE,Electronics,Bad status,paused\n"
    ).encode("utf-8")

    prev = client.post(
        "/api/import/preview",
        data={"entity_type": "departments"},
        files={"file": ("depts.csv", bad_csv, "text/csv")},
    )
    assert prev.status_code == 200
    pdata = prev.json()
    assert pdata["valid_count"] == 1
    assert pdata["invalid_count"] == 3
    assert "Duplicate department code" in pdata["error_csv"]
    assert "code is required" in pdata["error_csv"]

    # Confirm imports only the 1 valid row
    conf = client.post("/api/import/confirm", json={"preview_id": pdata["preview_id"]})
    assert conf.status_code == 200
    assert conf.json()["imported_count"] == 1
    assert conf.json()["rejected_count"] == 3
    assert len(client.get("/api/departments").json()) == 1

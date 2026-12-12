from pathlib import Path
from fastapi.testclient import TestClient


def _setup_timetable(client: TestClient) -> dict:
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
        client.post("/api/import/confirm", json={"preview_id": prev.json()["preview_id"]})

    gen = client.post(
        "/api/scheduling/generate",
        json={"name": "Conflict & Export Timetable", "time_limit_seconds": 20},
    )
    assert gen.status_code == 201
    tt_id = gen.json()["timetable"]["id"]
    return client.get(f"/api/scheduling/timetables/{tt_id}").json()


def test_faculty_unavailability_and_room_outage_resolution(client: TestClient) -> None:
    detail = _setup_timetable(client)
    tt_id = detail["id"]
    sessions = detail["sessions"]

    # Scenario A: Faculty unavailability on a scheduled lecture
    lec = next(s for s in sessions if s["session_type"] == "lecture")
    fac_conflict_res = client.post(
        "/api/conflicts/faculty-unavailability",
        json={
            "timetable_id": tt_id,
            "faculty_id": lec["faculty_id"],
            "day_of_week": lec["day_of_week"],
            "start_time": lec["start_time"],
            "end_time": lec["end_time"],
            "reason": "Medical leave",
        },
    )
    assert fac_conflict_res.status_code == 201, fac_conflict_res.text
    fac_conflict = fac_conflict_res.json()
    assert lec["id"] in fac_conflict["affected_session_ids"]
    recs = fac_conflict["recommendations"]
    assert len(recs) >= 1
    scores = [r["disruption_score"] for r in recs]
    assert scores == sorted(scores)
    assert recs[0]["validation_passed"] is True

    app_res = client.post(f"/api/conflicts/recommendations/{recs[0]['id']}/approve")
    assert app_res.status_code == 200
    assert app_res.json()["validation"]["is_valid"] is True

    # Scenario B: Room outage on a scheduled laboratory
    updated_detail = client.get(f"/api/scheduling/timetables/{tt_id}").json()
    lab = next(s for s in updated_detail["sessions"] if s["session_type"] == "laboratory")
    room_conflict_res = client.post(
        "/api/conflicts/room-outage",
        json={
            "timetable_id": tt_id,
            "room_id": lab["room_id"],
            "day_of_week": lab["day_of_week"],
            "start_time": lab["start_time"],
            "end_time": lab["end_time"],
            "reason": "Lab projector and network maintenance",
        },
    )
    assert room_conflict_res.status_code == 201, room_conflict_res.text
    room_conflict = room_conflict_res.json()
    assert lab["id"] in room_conflict["affected_session_ids"]
    lab_recs = room_conflict["recommendations"]
    assert len(lab_recs) >= 1

    if len(lab_recs) > 1:
        rej = client.post(f"/api/conflicts/recommendations/{lab_recs[1]['id']}/reject")
        assert rej.status_code == 200

    app_lab = client.post(f"/api/conflicts/recommendations/{lab_recs[0]['id']}/approve")
    assert app_lab.status_code == 200
    assert app_lab.json()["validation"]["is_valid"] is True


def test_pdf_exports_analytics_and_removed_features(client: TestClient) -> None:
    detail = _setup_timetable(client)
    tt_id = detail["id"]

    # Removed optimization endpoints must return 404
    assert client.post("/api/optimization/run", json={"timetable_id": tt_id}).status_code == 404
    assert client.get("/api/optimization/results/1").status_code == 404

    # Removed ICS export endpoint must return 404
    assert client.get(f"/api/export/timetable/{tt_id}/ics?scope=batch").status_code == 404

    # PDF Export (batch, faculty, room, department) remains functional
    for scope in ("batch", "faculty", "room", "department"):
        pdf_res = client.get(f"/api/export/timetable/{tt_id}/pdf?scope={scope}")
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content[:4] == b"%PDF"

    # Analytics endpoints
    ov = client.get("/api/analytics/overview")
    assert ov.status_code == 200
    assert ov.json()["counts"]["departments"] == 3
    assert ov.json()["counts"]["scheduled_sessions"] > 0

    assert client.get("/api/analytics/faculty-utilization").status_code == 200
    assert client.get("/api/analytics/room-utilization").status_code == 200
    assert client.get("/api/analytics/scheduling-quality").status_code == 200

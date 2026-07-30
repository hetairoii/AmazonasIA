import datetime

from fastapi.testclient import TestClient

from src.analityc.storage.models import VisitRecord
from src.analityc.storage.repository import VisitRepository
from src.app.app import app

client = TestClient(app)


def _seed_one_visit():
    repo = VisitRepository()  # usa REPORTS_DB_PATH fijado por conftest
    now = datetime.datetime.now(datetime.timezone.utc)
    repo.insert_visit(VisitRecord(
        camera_id="api-test-cam",
        started_at=now - datetime.timedelta(seconds=45),
        ended_at=now,
        dwell_seconds=45,
        gender="Mujer",
        age_range="26-35",
        source="exit_roi",
        track_id=1,
    ))


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "active"


def test_status_endpoint():
    resp = client.get("/api/v1/status")
    assert resp.status_code == 200
    assert resp.json()["service"] == "SERVER-IA Amazonas"


def test_reports_summary_today():
    _seed_one_visit()
    today = datetime.date.today().isoformat()
    resp = client.get(f"/api/v1/reports/summary?date_from={today}&date_to={today}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_visits"] >= 1
    assert body["date_from"] == today
    assert body["date_to"] == today


def test_visits_endpoint_pagination_shape():
    _seed_one_visit()
    today = datetime.date.today().isoformat()
    resp = client.get(f"/api/v1/visits?date_from={today}&date_to={today}&limit=5&offset=0")
    assert resp.status_code == 200
    body = resp.json()
    assert "items" in body and "total" in body
    assert body["limit"] == 5
    assert body["offset"] == 0


def test_breakdown_by_gender_rejects_invalid_by():
    resp = client.get("/api/v1/reports/breakdown?by=not_a_real_dimension")
    assert resp.status_code == 422  # violacion del pattern del enum


def test_export_csv_has_header_and_content_type():
    _seed_one_visit()
    today = datetime.date.today().isoformat()
    resp = client.get(f"/api/v1/export/visits.csv?date_from={today}&date_to={today}")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert resp.text.splitlines()[0].startswith("id,person_uid,track_id")


def test_live_stats_returns_object():
    resp = client.get("/api/v1/live/stats")
    assert resp.status_code == 200
    assert isinstance(resp.json(), dict)

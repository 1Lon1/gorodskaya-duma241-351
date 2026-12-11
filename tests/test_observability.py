import json
import logging
from io import StringIO

from observability import logger
from sqlalchemy.exc import OperationalError


def test_request_logs_ignore_secrets_and_use_route_templates(client):
    stream = StringIO()
    handler = logging.StreamHandler(stream)
    logger.addHandler(handler)
    try:
        response = client.post(
            "/api/auth/login?token=query-test-value",
            headers={
                "Authorization": "Bearer header-test-value",
                "X-Request-ID": "caller-test-value",
            },
            json={"username": "missing", "password": "password-test-value"},
        )
        unknown = client.get("/path-test-value")
    finally:
        logger.removeHandler(handler)

    assert response.status_code == 401
    assert unknown.status_code == 404
    login, not_found = map(json.loads, stream.getvalue().splitlines())
    assert login["route"] == "/api/auth/login"
    assert login["request_id"] == response.headers["X-Request-ID"]
    assert login["result"] == "error"
    assert not_found["route"] == "unmatched"
    assert "-test-value" not in stream.getvalue()


def test_database_failure_changes_readiness_and_metrics(client, monkeypatch):
    def offline(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, ValueError("secret-test-value"))

    assert client.get("/api/ready").json()["database"] == "up"
    monkeypatch.setattr("sqlalchemy.orm.Session.execute", offline)
    assert client.get("/api/health").status_code == 200
    response = client.get("/api/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "component": "database"}
    metrics = client.get("/metrics").text
    assert "duma_database_ready 0.0" in metrics
    assert "duma_app_up 1.0" in metrics
    assert "secret-test-value" not in response.text + metrics


def test_attendance_summary_and_business_metric(client):
    def attendance_count():
        metrics = client.get("/metrics").text.splitlines()
        prefix = "duma_attendance_created_total "
        sample = next(line for line in metrics if line.startswith(prefix))
        return float(sample.split()[1])

    before = attendance_count()
    client.post("/api/auth/register", json={"username": "lr8", "password": "unit-only"})
    token = client.post(
        "/api/auth/login", json={"username": "lr8", "password": "unit-only"}
    ).json()["access_token"]
    first = client.post(
        "/api/deputies",
        headers={"Authorization": f"Bearer {token}"},
        json={"full_name": "Test deputy"},
    ).json()["id"]
    commission = client.post(
        "/api/commissions", json={"name": "Test commission"}
    ).json()
    meeting = client.post(
        "/api/meetings",
        json={
            "title": "Test meeting",
            "date": "2026-12-01",
            "commission_id": commission["id"],
        },
    ).json()["id"]
    path = f"/api/meetings/{meeting}/attendance"
    assert client.get(f"{path}/summary").json()["total"] == 0
    saved = client.post(path, json={"deputy_id": first, "status": "present"})
    assert saved.status_code == 200
    assert client.get(f"{path}/summary").json() == {
        "meeting_id": meeting,
        "total": 1,
        "by_status": {"present": 1},
    }
    assert client.get("/api/meetings/9999/attendance/summary").status_code == 404
    assert attendance_count() == before + 1

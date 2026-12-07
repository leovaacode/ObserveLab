import pytest

from fastapi.testclient import TestClient

from app import database
from app.main import app


@pytest.fixture(scope="module")
def client(tmp_path_factory):

    # Utiliza um banco exclusivo para os testes.
    # Preserva os dados reais da aplicação.

    original_path = database.DB_PATH

    database.DB_PATH = (
        tmp_path_factory.mktemp("database") / "test.db"
    )

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        database.DB_PATH = original_path


def test_health_check(client):

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_normal_operation(client):

    response = client.post("/api/simulate/normal")

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert "X-Trace-ID" in response.headers


def test_slow_operation(client):

    response = client.post("/api/simulate/slow")

    assert response.status_code == 200
    assert response.json()["duration_ms"] >= 3000


def test_internal_error(client):

    response = client.post("/api/simulate/error")

    assert response.status_code == 500


def test_database_failure(client):

    response = client.post("/api/simulate/database")

    assert response.status_code == 503


def test_concurrent_operations(client):

    response = client.post(
        "/api/simulate/load?operations=10"
    )

    assert response.status_code == 200
    assert response.json()["operations"] == 10


def test_metrics(client):

    response = client.get("/api/metrics")

    assert response.status_code == 200

    data = response.json()

    assert "total_requests" in data
    assert "total_errors" in data
    assert "error_rate" in data
    assert "avg_latency_ms" in data


def test_logs(client):

    client.post("/api/simulate/error")

    response = client.get("/api/logs?level=ERROR")

    assert response.status_code == 200

    logs = response.json()

    assert len(logs) > 0

    assert all(
        log["level"] == "ERROR"
        for log in logs
    )


def test_integrated_observability(client):

    response = client.post("/api/simulate/database")

    trace_id = response.headers["X-Trace-ID"]

    trace_response = client.get(
        f"/api/traces/{trace_id}"
    )

    assert trace_response.status_code == 200

    data = trace_response.json()

    assert data["trace_id"] == trace_id
    assert data["request"] is not None
    assert data["request"]["status_code"] == 503

    assert len(data["spans"]) > 0
    assert len(data["logs"]) > 0

    assert all(
        span["trace_id"] == trace_id
        for span in data["spans"]
    )

    assert all(
        log["trace_id"] == trace_id
        for log in data["logs"]
    )

    assert any(
        span["name"] == "database_connection"
        and span["status"] == "ERROR"
        for span in data["spans"]
    )


def test_alerts(client):

    client.post("/api/simulate/error")

    response = client.get("/api/alerts")

    assert response.status_code == 200

    alerts = response.json()

    assert any(
        alert["severity"] == "critical"
        for alert in alerts
    )


def test_invalid_trace(client):

    response = client.get(
        "/api/traces/invalid-trace"
    )

    assert response.status_code == 404


def test_load_limit(client):

    response = client.post(
        "/api/simulate/load?operations=100"
    )

    assert response.status_code == 422


def test_frontend(client):

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
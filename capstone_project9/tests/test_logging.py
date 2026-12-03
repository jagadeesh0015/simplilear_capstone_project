import io
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor

import pytest
import structlog
from fastapi.testclient import TestClient

from app.db.database import get_session
from app.main import app


@pytest.fixture
def rendered_logs(client, monkeypatch):
    output = io.StringIO()
    handler = logging.StreamHandler(output)
    handler.setFormatter(logging.Formatter("%(message)s"))
    handler._netpulse_handler = True
    monkeypatch.setattr(logging.getLogger("netpulse"), "handlers", [handler])
    return output


def events(output):
    return [json.loads(line) for line in output.getvalue().splitlines()]


def test_request_ids_and_completion_logs(client, rendered_logs):
    generated = client.get("/health")
    assert re.fullmatch(r"[0-9a-f]{32}", generated.headers["X-Request-ID"])
    supplied = client.get("/health?token=DEMO-DO-NOT-USE", headers={"X-Request-ID": "lab-trace-101"})
    assert supplied.headers["X-Request-ID"] == "lab-trace-101"
    for invalid in ["bad id", "x" * 65, "", "bad/id"]:
        response = client.get("/health", headers={"X-Request-ID": invalid})
        assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])
    entries = events(rendered_logs)
    assert len(entries) == 6
    assert all(entry["event"] == "request_completed" and entry["level"] == "info" for entry in entries)
    assert all("timestamp" in entry and entry["status_code"] == 200 and entry["duration_ms"] >= 0 for entry in entries)
    assert entries[1]["request_id"] == "lab-trace-101"
    assert entries[1]["path"] == "/health"
    assert "DEMO-DO-NOT-USE" not in rendered_logs.getvalue()


def test_correlated_business_events_and_alerts(client, rendered_logs):
    device = {
        "device_id": "RTR-401", "name": "Branch Router", "device_type": "router",
        "ip_address": "192.168.10.41", "status": "online",
    }
    assert client.post("/devices", json=device, headers={"X-Request-ID": "register-401"}).status_code == 201
    headers = {"X-Request-ID": "lab-trace-401"}
    response = client.patch("/devices/RTR-401/status", json={"status": "offline"}, headers=headers)
    assert response.status_code == 200 and response.headers["X-Request-ID"] == "lab-trace-401"
    assert client.patch("/devices/RTR-401/status", json={"status": "offline"}, headers=headers).status_code == 200
    assert len(client.get("/alerts").json()) == 1
    entries = events(rendered_logs)
    assert [entry["event"] for entry in entries if entry.get("request_id") == "register-401"] == [
        "device_registration_requested", "device_registered", "request_completed",
    ]
    trace = [entry for entry in entries if entry.get("request_id") == "lab-trace-401"]
    assert [entry["event"] for entry in trace] == [
        "device_status_changed", "offline_alert_created", "request_completed", "request_completed",
    ]
    assert all(entry.get("device_id") == "RTR-401" for entry in trace[:2])
    assert trace[2]["path"] == "/devices/{device_id}/status"


def test_handled_error_logged_once(client, rendered_logs):
    response = client.get("/devices/unknown-404?token=DEMO-DO-NOT-USE", headers={"X-Request-ID": "lab-trace-301"})
    assert response.status_code == 404
    trace = events(rendered_logs)
    assert [entry["event"] for entry in trace] == ["device_error", "request_completed"]
    assert trace[0]["level"] == "warning" and trace[0]["error_type"] == "DeviceNotFoundError"
    assert trace[0]["device_id"] == "unknown-404" and trace[0]["request_id"] == "lab-trace-301"
    assert trace[1]["status_code"] == 404 and trace[1]["path"] == "/devices/{device_id}"
    assert "DEMO-DO-NOT-USE" not in rendered_logs.getvalue()


def test_duplicate_and_invalid_device_id_are_safely_logged(client, rendered_logs):
    device = {
        "device_id": "unsafe id", "name": "Router", "device_type": "router",
        "ip_address": "192.168.10.41", "status": "online",
    }
    assert client.post("/devices", json=device).status_code == 201
    response = client.post("/devices", json=device, headers={"X-Request-ID": "duplicate-401"})
    assert response.status_code == 409
    trace = [entry for entry in events(rendered_logs) if entry.get("request_id") == "duplicate-401"]
    warnings = [entry for entry in trace if entry["level"] == "warning"]
    assert len(warnings) == 1
    assert warnings[0]["error_type"] == "DeviceAlreadyExistsError"
    assert warnings[0]["device_id"] == "[invalid]"
    assert trace[-1]["event"] == "request_completed" and trace[-1]["status_code"] == 409


def test_sensitive_fields_are_redacted(client, rendered_logs):
    structlog.get_logger("netpulse").info(
        "redaction_demo", token="DEMO-DO-NOT-USE", Password="fake", API_KEY="fake",
        Authorization="fake", Secret="fake", device_id="RTR-TEST",
    )
    entry = events(rendered_logs)[0]
    assert entry["token"] == entry["Password"] == entry["API_KEY"] == entry["Authorization"] == entry["Secret"] == "***"
    assert entry["device_id"] == "RTR-TEST"
    assert "DEMO-DO-NOT-USE" not in rendered_logs.getvalue()


def test_login_secrets_are_not_logged(client, rendered_logs):
    response = client.post('/auth/login', json={'username': 'missing', 'password': 'FAKE-DO-NOT-LOG'})
    assert response.status_code == 401
    assert 'FAKE-DO-NOT-LOG' not in rendered_logs.getvalue()


def test_unexpected_error_is_safe_and_has_request_id(client, rendered_logs):
    def failing_session():
        raise RuntimeError("DEMO-DO-NOT-USE")
        yield

    app.dependency_overrides[get_session] = failing_session
    with TestClient(app, raise_server_exceptions=False) as failing_client:
        response = failing_client.get("/devices", headers={"X-Request-ID": "failure-401"})
    assert response.status_code == 500 and response.headers["X-Request-ID"] == "failure-401"
    trace = events(rendered_logs)
    assert [entry["event"] for entry in trace] == ["request_failed", "request_completed"]
    assert trace[0]["level"] == "error" and trace[0]["error_type"] == "RuntimeError"
    assert trace[0]["traceback"] and trace[1]["status_code"] == 500
    assert all(entry["request_id"] == "failure-401" for entry in trace)
    assert "DEMO-DO-NOT-USE" not in rendered_logs.getvalue()


def test_concurrent_requests_keep_distinct_context(client, rendered_logs):
    request_ids = [f"concurrent-{index}" for index in range(8)]
    with ThreadPoolExecutor(max_workers=4) as executor:
        responses = list(executor.map(lambda value: client.get("/health", headers={"X-Request-ID": value}), request_ids))
    assert [response.headers["X-Request-ID"] for response in responses] == request_ids
    assert sorted(entry["request_id"] for entry in events(rendered_logs)) == sorted(request_ids)
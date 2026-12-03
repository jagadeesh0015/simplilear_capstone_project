from contextlib import contextmanager

import pytest

from app.db.database import get_session
from app.main import app


def test_api_workflow(client):
    device = {
        "device_id": "RTR-101", "name": "Branch Router", "device_type": "router",
        "ip_address": "192.168.10.1", "status": "online",
    }
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/devices", json=device).status_code == 201
    assert client.post("/devices", json=device).status_code == 409
    assert client.get("/devices").json() == [device]
    assert client.get("/devices/RTR-101").json() == device
    assert client.get("/devices/missing").status_code == 404
    assert client.patch("/devices/missing/status", json={"status": "offline"}).status_code == 404
    for _ in range(2):
        response = client.patch("/devices/RTR-101/status", json={"status": "offline"})
        assert response.status_code == 200
        assert response.json()["status"] == "offline"
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["device_id"] == "RTR-101"


@pytest.mark.parametrize("field,value", [
    ("ip_address", "not-an-ip"), ("ip_address", "::1"),
    ("device_type", "desktop"), ("status", "unknown"),
    ("device_id", ""), ("device_id", "   "), ("name", ""), ("name", "   "),
])
def test_invalid_device_fields(client, field, value):
    device = {
        "device_id": "RTR-101", "name": "Branch Router", "device_type": "router",
        "ip_address": "192.168.10.1", "status": "online",
    }
    device[field] = value
    assert client.post("/devices", json=device).status_code == 422


def test_openapi_contract(client):
    schema = client.get("/openapi.json").json()
    assert sum(len(methods) for methods in schema["paths"].values()) == 11
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]
    assert client.get("/docs").status_code == 200


def test_analytics_endpoint(client):
    empty = client.get("/analytics/devices", headers={"X-Request-ID": "analytics-test"})
    assert empty.status_code == 200
    assert empty.headers["X-Request-ID"] == "analytics-test"
    assert empty.json()["total_devices"] == 0
    assert empty.json()["total_alerts"] == 0
    assert empty.json()["alerts_by_device"] == []
    assert empty.json()["latest_alerts"] == []

    device = {"device_id": "RTR-1", "name": "Router", "device_type": "router", "ip_address": "192.168.10.1"}
    assert client.post("/devices", json=device).status_code == 201
    assert client.patch("/devices/RTR-1/status", json={"status": "offline"}).status_code == 200
    result = client.get("/analytics/devices").json()
    assert (result["total_devices"], result["online_count"], result["offline_count"], result["total_alerts"]) == (1, 0, 1, 1)
    assert result["alerts_by_device"][0]["alert_count"] == 1
    assert result["latest_alerts"][0]["device_id"] == "RTR-1"


def test_summary_and_probe_do_not_change_state(client):
    assert client.get("/devices/summary").json() == {
        "total_devices": 0, "online_count": 0, "offline_count": 0, "device_types": [],
    }
    router = {
        "device_id": "RTR-101", "name": "Branch Router", "device_type": "router",
        "ip_address": "192.168.10.1", "status": "online",
    }
    switch = {
        "device_id": "SW-102", "name": "Floor Switch", "device_type": "switch",
        "ip_address": "192.168.10.2", "status": "online",
    }
    assert client.post("/devices", json=router).status_code == 201
    assert client.post("/devices", json=switch).status_code == 201
    assert client.get("/devices/summary").json() == {
        "total_devices": 2, "online_count": 2, "offline_count": 0,
        "device_types": ["router", "switch"],
    }
    assert client.post("/devices", json=router).json() == {"detail": "Device ID already exists"}
    assert client.get("/devices/missing").json() == {"detail": "Device not found"}
    assert client.get("/devices/missing/probe").status_code == 404
    assert client.patch("/devices/RTR-101/status", json={"status": "bad"}).status_code == 422
    for _ in range(2):
        assert client.patch("/devices/RTR-101/status", json={"status": "offline"}).status_code == 200
    before = client.get("/alerts").json()
    assert len(before) == 1
    assert client.get("/devices/RTR-101/probe").json() == {
        "device_id": "RTR-101", "reachable": True, "simulated": True,
    }
    assert client.get("/devices/RTR-101").json()["status"] == "offline"
    assert client.get("/alerts").json() == before
    assert client.get("/devices/summary").json() == {
        "total_devices": 2, "online_count": 1, "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_request_failure_rolls_back_status_and_alert(client):
    device = {
        "device_id": "RTR-101", "name": "Branch Router", "device_type": "router",
        "ip_address": "192.168.10.1", "status": "online",
    }
    assert client.post("/devices", json=device).status_code == 201
    original_session = app.dependency_overrides[get_session]

    def failing_session():
        with contextmanager(original_session)() as session:
            yield session
            session.flush()
            raise RuntimeError("injected request failure")

    app.dependency_overrides[get_session] = failing_session
    with pytest.raises(RuntimeError, match="injected request failure"):
        client.patch("/devices/RTR-101/status", json={"status": "offline"})

    app.dependency_overrides[get_session] = original_session
    assert client.get("/devices/RTR-101").json()["status"] == "online"
    assert client.get("/alerts").json() == []


def test_device_list_filters_and_pagination(client):
    for index in reversed(range(25)):
        response = client.post("/devices", json={
            "device_id": f"DEV-{index:02d}",
            "name": f"{'Cisco' if index % 2 == 0 else 'Branch'} {index}",
            "device_type": "router" if index % 2 == 0 else "switch",
            "ip_address": f"192.168.10.{index + 1}",
            "status": "offline" if index % 3 == 0 else "online",
        })
        assert response.status_code == 201

    devices = client.get("/devices").json()
    assert len(devices) == 25
    assert [device["device_id"] for device in devices] == sorted(device["device_id"] for device in devices)
    assert all(device["status"] == "offline" for device in client.get("/devices?status=offline").json())
    assert all(device["device_type"] == "router" for device in client.get("/devices?device_type=router").json())
    assert len(client.get("/devices?search=cIsCo").json()) == 13
    assert client.get("/devices?limit=5&offset=5").json() == devices[5:10]
    assert client.get("/devices?offset=2").json() == devices[2:22]
    assert client.get("/devices?limit=5").json() == devices[:5]
    assert len(client.get("/devices?status=offline&device_type=router&search=cisco").json()) == 5
    for query in ("limit=0", "limit=101", "offset=-1", "status=broken", "device_type=broken"):
        assert client.get(f"/devices?{query}").status_code == 422
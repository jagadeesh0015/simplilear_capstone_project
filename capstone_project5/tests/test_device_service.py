import asyncio

import pytest

from app.models import DeviceCreate, StatusUpdate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from app.services.probe import simulate_device_probe


@pytest.fixture
def service():
    return DeviceService(InMemoryDeviceRepository())


@pytest.fixture
def device():
    return DeviceCreate(
        device_id="RTR-101", name="Branch Router", device_type="router",
        ip_address="192.168.10.1",
    )


def test_registration(service, device):
    registered = service.register(device)
    assert registered.status == "online"
    assert service.get(device.device_id) == registered
    assert service.list() == [registered]


def test_duplicate_registration(service, device):
    service.register(device)
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)


def test_missing_device(service):
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")
    with pytest.raises(DeviceNotFoundError):
        service.update_status("missing", StatusUpdate(status="offline"))


def test_initial_offline_registration_has_no_alert(service, device):
    service.register(device.model_copy(update={"status": "offline"}))
    assert service.list_alerts() == []


def test_offline_transition_and_repeated_update(service, device):
    service.register(device)
    assert service.update_status(device.device_id, StatusUpdate(status="offline")).status == "offline"
    alert = service.list_alerts()[0]
    assert alert.device_id == device.device_id
    assert "offline" in alert.message
    assert alert.timestamp.utcoffset().total_seconds() == 0
    service.update_status(device.device_id, StatusUpdate(status="offline"))
    assert len(service.list_alerts()) == 1
    service.update_status(device.device_id, StatusUpdate(status="online"))
    service.update_status(device.device_id, StatusUpdate(status="offline"))
    assert len(service.list_alerts()) == 2


def test_repository_returns_copies(service, device):
    registered = service.register(device)
    registered.name = "Changed"
    assert service.get(device.device_id).name == "Branch Router"
    service.update_status(device.device_id, StatusUpdate(status="offline"))
    alert = service.list_alerts()[0]
    alert.message = "Changed"
    assert service.list_alerts()[0].message != "Changed"


def test_empty_summary(service):
    assert service.get_device_summary().model_dump() == {
        "total_devices": 0, "online_count": 0, "offline_count": 0, "device_types": [],
    }


def test_populated_summary_has_unique_sorted_types(service, device):
    service.register(device)
    service.register(DeviceCreate(
        device_id="SW-102", name="Switch", device_type="switch", ip_address="192.168.10.2",
    ))
    service.register(DeviceCreate(
        device_id="RTR-103", name="Router", device_type="router", ip_address="192.168.10.3",
        status="offline",
    ))
    assert service.get_device_summary().model_dump() == {
        "total_devices": 3, "online_count": 2, "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_simulated_probe():
    assert asyncio.run(simulate_device_probe("RTR-101")) == {
        "device_id": "RTR-101", "reachable": True, "simulated": True,
    }
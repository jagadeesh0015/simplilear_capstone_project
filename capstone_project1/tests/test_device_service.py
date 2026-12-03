import pytest

from app.models import DeviceCreate, StatusUpdate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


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
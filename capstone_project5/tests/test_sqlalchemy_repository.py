import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, session_scope
from app.models import DeviceCreate, StatusUpdate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError, DeviceService
from scripts.seed_devices import DEVICES, seed_devices


@pytest.fixture
def session_factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def device():
    return DeviceCreate(
        device_id="RTR-101", name="Branch Router", device_type="router", ip_address="192.168.10.1",
    )


def test_persistence_and_business_rules(session_factory, device):
    with session_scope(session_factory) as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(device)
        service.register(DeviceCreate(
            device_id="SW-102", name="Switch", device_type="switch", ip_address="192.168.10.2",
        ))
        with pytest.raises(DeviceAlreadyExistsError):
            service.register(device)
        with pytest.raises(DeviceNotFoundError):
            service.get("missing")
        assert service.get_device_summary().total_devices == 2

    with session_scope(session_factory) as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get(device.device_id).status == "online"
        service.update_status(device.device_id, StatusUpdate(status="offline"))
        service.update_status(device.device_id, StatusUpdate(status="offline"))

    with session_scope(session_factory) as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get(device.device_id).status == "offline"
        assert service.get_device_summary().model_dump() == {
            "total_devices": 2, "online_count": 1, "offline_count": 1,
            "device_types": ["router", "switch"],
        }
        alerts = service.list_alerts()
        assert len(alerts) == 1
        assert alerts[0].device_id == device.device_id
        assert alerts[0].timestamp.utcoffset().total_seconds() == 0


def test_failed_transaction_rolls_back_status_and_alert(session_factory, device):
    with session_scope(session_factory) as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(device)

    with pytest.raises(RuntimeError, match="injected failure"):
        with session_scope(session_factory) as session:
            service = DeviceService(SQLAlchemyDeviceRepository(session))
            service.update_status(device.device_id, StatusUpdate(status="offline"))
            session.flush()
            raise RuntimeError("injected failure")

    with session_scope(session_factory) as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get(device.device_id).status == "online"
        assert service.list_alerts() == []


def test_seed_is_idempotent_and_preserves_existing_devices(session_factory, device):
    with session_scope(session_factory) as session:
        repository = SQLAlchemyDeviceRepository(session)
        repository.add_device(device)
        assert seed_devices(repository) == (15, 0)
    with session_scope(session_factory) as session:
        repository = SQLAlchemyDeviceRepository(session)
        assert seed_devices(repository) == (0, 15)
        devices = repository.list_devices()
        assert len(devices) == 16
        assert repository.get_device(device.device_id).name == device.name
        assert {(item.name, item.device_type, str(item.ip_address), item.status) for item in devices if item.device_id != device.device_id} == set(DEVICES)
        assert repository.list_alerts() == []


def test_seed_skips_existing_name_or_address(session_factory):
    with session_scope(session_factory) as session:
        repository = SQLAlchemyDeviceRepository(session)
        original = DeviceCreate(
            device_id="existing-uuid-style-id", name="Existing Device", device_type="server",
            ip_address="192.168.60.11", status="offline",
        )
        repository.add_device(original)
        assert seed_devices(repository) == (14, 1)
        assert repository.get_device(original.device_id).model_dump() == original.model_dump()

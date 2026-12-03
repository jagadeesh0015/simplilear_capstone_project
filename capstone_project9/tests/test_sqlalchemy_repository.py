from datetime import datetime, timezone
import sqlite3

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, session_scope
from app.db.models import UserRow
from app.models import AlertResponse, DeviceCreate, StatusUpdate
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.schemas import UserResponse
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError, DeviceService
from scripts.seed_devices import DEVICES, seed_devices
from scripts.seed_demo_alerts import backup_database, cleanup_demo_alerts, seed_demo_alerts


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


def test_analytics_grouping_joins_and_latest_alerts(session_factory):
    with session_scope(session_factory) as session:
        repository = SQLAlchemyDeviceRepository(session)
        for device_id, device_type, status in [("R1", "router", "online"), ("S1", "switch", "offline"), ("S2", "server", "online")]:
            repository.add_device(DeviceCreate(device_id=device_id, name=device_id, device_type=device_type,
                                               ip_address="192.168.1.1", status=status))
        timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for device_id, message in [("R1", "first"), ("R1", "latest tie"), ("S1", "switch alert"), ("missing", "orphan")]:
            repository.save_alert(AlertResponse(device_id=device_id, message=message, timestamp=timestamp))
        session.flush()
        result = AnalyticsRepository(session).get_device_analytics()
        assert (result.total_devices, result.online_count, result.offline_count, result.total_alerts) == (3, 2, 1, 4)
        assert [item.model_dump() for item in result.by_type] == [
            {"device_type": "router", "online_count": 1, "offline_count": 0},
            {"device_type": "switch", "online_count": 0, "offline_count": 1},
            {"device_type": "server", "online_count": 1, "offline_count": 0},
        ]
        assert [(item.device_id, item.alert_count) for item in result.alerts_by_device] == [("R1", 2), ("S1", 1), ("S2", 0)]
        assert [(item.device_id, item.alert_count) for item in result.repeated_alert_devices] == [("R1", 2)]
        assert {item.device_id: item.message for item in result.latest_alerts} == {"R1": "latest tie", "S1": "switch alert"}
        assert all(item.timestamp.utcoffset().total_seconds() == 0 for item in result.latest_alerts)


def test_demo_alert_seed_and_cleanup_preserve_data(session_factory, device):
    with session_scope(session_factory) as session:
        repository = SQLAlchemyDeviceRepository(session)
        repository.add_device(device)
        repository.save_alert(AlertResponse(device_id=device.device_id, message="existing alert", timestamp=datetime.now(timezone.utc)))
    with session_scope(session_factory) as session:
        inserted, skipped, alert_ids = seed_demo_alerts(session)
        assert (inserted, skipped) == (4, 0)
        assert len(set(alert_ids)) == 4
    with session_scope(session_factory) as session:
        assert seed_demo_alerts(session) == (0, 4, alert_ids)
        analytics = AnalyticsRepository(session).get_device_analytics()
        assert analytics.total_alerts == 5
        assert analytics.repeated_alert_devices[0].alert_count == 5
        assert cleanup_demo_alerts(session) == 4
    with session_scope(session_factory) as session:
        repository = SQLAlchemyDeviceRepository(session)
        assert repository.get_device(device.device_id).name == device.name
        assert [alert.message for alert in repository.list_alerts()] == ["existing alert"]
        assert cleanup_demo_alerts(session) == 0


def test_demo_alert_seed_requires_existing_device(session_factory):
    with session_scope(session_factory) as session:
        with pytest.raises(ValueError, match="at least one device"):
            seed_demo_alerts(session)


def test_database_backup_is_a_readable_snapshot(tmp_path):
    database_path = tmp_path / "original.db"
    with sqlite3.connect(database_path) as connection:
        connection.execute("CREATE TABLE sample (value TEXT)")
        connection.execute("INSERT INTO sample VALUES ('original')")
    backup_path = backup_database(database_path)
    with sqlite3.connect(backup_path) as backup:
        assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert backup.execute("SELECT value FROM sample").fetchone() == ("original",)


def test_user_schema_omits_password_hash(session_factory):
    with session_scope(session_factory) as session:
        user = UserRow(username="example", hashed_password="example-hash", role="viewer")
        session.add(user)
        session.flush()
        result = UserResponse.model_validate(user).model_dump()
        assert result["username"] == "example" and result["role"] == "viewer"
        assert "hashed_password" not in result
        assert result["created_at"].utcoffset().total_seconds() == 0


def test_user_constraints(session_factory):
    with session_scope(session_factory) as session:
        session.add(UserRow(username="example", hashed_password="hash", role="admin"))
    with pytest.raises(IntegrityError):
        with session_scope(session_factory) as session:
            session.add(UserRow(username="example", hashed_password="other", role="viewer"))
    with pytest.raises(IntegrityError):
        with session_scope(session_factory) as session:
            session.add(UserRow(username="other", hashed_password="hash", role="unknown"))
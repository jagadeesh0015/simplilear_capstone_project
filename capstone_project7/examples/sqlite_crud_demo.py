from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, session_scope
from app.db.models import DeviceRow
from app.models import DeviceCreate, StatusUpdate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService


def main() -> None:
    with TemporaryDirectory() as directory:
        engine = create_engine(f"sqlite:///{Path(directory) / 'crud.db'}")
        try:
            Base.metadata.create_all(engine)
            factory = sessionmaker(bind=engine, expire_on_commit=False)

            with session_scope(factory) as session:
                service = DeviceService(SQLAlchemyDeviceRepository(session))
                device = service.register(DeviceCreate(
                    device_id="DEMO-1", name="Demo Router", device_type="router",
                    ip_address="192.168.10.1",
                ))
                print(f"Create: registered {device.device_id}")

            with session_scope(factory) as session:
                service = DeviceService(SQLAlchemyDeviceRepository(session))
                print(f"Read: {service.get('DEMO-1').model_dump(mode='json')}")
                updated = service.update_status("DEMO-1", StatusUpdate(status="offline"))
                print(f"Update: status is {updated.status}")

            with session_scope(factory) as session:
                row = session.get(DeviceRow, "DEMO-1")
                session.delete(row)
                print("Delete: removed DEMO-1 from the temporary database")

            with session_scope(factory) as session:
                print(f"After delete: {session.get(DeviceRow, 'DEMO-1')}")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
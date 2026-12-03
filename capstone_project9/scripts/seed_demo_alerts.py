import argparse
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal, engine, session_scope
from app.db.models import AlertRow, DeviceRow

DEMO_MESSAGES = (
    "[NETPULSE-DEMO-H7:01] Demonstration alert 1",
    "[NETPULSE-DEMO-H7:02] Demonstration alert 2",
    "[NETPULSE-DEMO-H7:03] Demonstration alert 3",
    "[NETPULSE-DEMO-H7:04] Demonstration alert 4",
)


def backup_database(database_path: Path) -> Path:
    database_path = database_path.resolve()
    if not database_path.is_file():
        raise FileNotFoundError(f"Database not found: {database_path}")
    backup_dir = database_path.parent / "backups"
    backup_dir.mkdir(exist_ok=True)
    backup_path = backup_dir / f"netpulse-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}.db"
    with closing(sqlite3.connect(f"{database_path.as_uri()}?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(backup_path)) as backup:
            source.backup(backup)
    return backup_path


def seed_demo_alerts(session: Session) -> tuple[int, int, list[int]]:
    devices = session.scalars(select(DeviceRow).order_by(DeviceRow.device_id)).all()
    if not devices:
        raise ValueError("Register at least one device before seeding demo alerts.")
    preferred = [device for device in devices if device.device_id in {"RTR-106", "RTR-101", "SW-102"}]
    ordered = preferred + [device for device in devices if device not in preferred]
    device_ids = [ordered[0].device_id, ordered[0].device_id,
                  ordered[min(1, len(ordered) - 1)].device_id,
                  ordered[min(2, len(ordered) - 1)].device_id]
    existing = {alert.message: alert for alert in session.scalars(select(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES)))}
    inserted = 0
    for message, device_id in zip(DEMO_MESSAGES, device_ids):
        if message not in existing:
            alert = AlertRow(device_id=device_id, message=message, timestamp=datetime.now(timezone.utc))
            session.add(alert)
            existing[message] = alert
            inserted += 1
    session.flush()
    return inserted, len(DEMO_MESSAGES) - inserted, [existing[message].id for message in DEMO_MESSAGES]


def cleanup_demo_alerts(session: Session) -> int:
    alerts = session.scalars(select(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES))).all()
    for alert in alerts:
        session.delete(alert)
    return len(alerts)


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up SQLite and seed or remove only Hands-on 7 demo alerts.")
    parser.add_argument("--cleanup", action="store_true", help="remove only the four marked demo alerts")
    arguments = parser.parse_args()
    backup_path = backup_database(Path(engine.url.database))
    print(f"Backup: {backup_path}")
    with session_scope(SessionLocal) as session:
        if arguments.cleanup:
            removed = cleanup_demo_alerts(session)
        else:
            inserted, skipped, alert_ids = seed_demo_alerts(session)
    if arguments.cleanup:
        print(f"Demo alerts removed: {removed}")
    else:
        print(f"Inserted: {inserted}; skipped: {skipped}; demo alert IDs: {alert_ids}")


if __name__ == "__main__":
    main()
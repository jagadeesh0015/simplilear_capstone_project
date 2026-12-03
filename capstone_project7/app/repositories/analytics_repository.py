from datetime import timezone

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import DeviceAlertCount, DeviceAnalytics, DeviceTypeAnalytics, LatestDeviceAlert


class AnalyticsRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_device_analytics(self) -> DeviceAnalytics:
        totals = self.session.execute(select(
            func.count(DeviceRow.device_id),
            func.coalesce(func.sum(case((DeviceRow.status == "online", 1), else_=0)), 0),
            func.coalesce(func.sum(case((DeviceRow.status == "offline", 1), else_=0)), 0),
        )).one()
        grouped = self.session.execute(
            select(DeviceRow.device_type, DeviceRow.status, func.count(DeviceRow.device_id))
            .where(and_(
                DeviceRow.device_type.in_(["router", "switch", "server"]),
                or_(DeviceRow.status == "online", DeviceRow.status == "offline"),
            ))
            .group_by(DeviceRow.device_type, DeviceRow.status)
            .order_by(DeviceRow.device_type, DeviceRow.status)
        ).all()
        counts = {device_type: {"online": 0, "offline": 0} for device_type in ("router", "switch", "server")}
        for device_type, status, count in grouped:
            counts[device_type][status] = count

        per_device = self.session.execute(
            select(DeviceRow.device_id, DeviceRow.name, func.count(AlertRow.id).label("alert_count"))
            .outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .order_by(DeviceRow.device_id)
        ).all()
        repeated = self.session.execute(
            select(DeviceRow.device_id, DeviceRow.name, func.count(AlertRow.id).label("alert_count"))
            .join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .having(func.count(AlertRow.id) > 1)
            .order_by(func.count(AlertRow.id).desc(), DeviceRow.device_id)
        ).all()

        ranked_alerts = select(
            AlertRow.id, AlertRow.device_id, AlertRow.message, AlertRow.timestamp,
            func.row_number().over(
                partition_by=AlertRow.device_id,
                order_by=(AlertRow.timestamp.desc(), AlertRow.id.desc()),
            ).label("position"),
        ).subquery()
        latest = self.session.execute(
            select(ranked_alerts.c.id, ranked_alerts.c.device_id, DeviceRow.name,
                   ranked_alerts.c.message, ranked_alerts.c.timestamp)
            .join(DeviceRow, DeviceRow.device_id == ranked_alerts.c.device_id)
            .where(ranked_alerts.c.position == 1)
            .order_by(ranked_alerts.c.timestamp.desc(), ranked_alerts.c.id.desc())
            .limit(10)
        ).all()

        return DeviceAnalytics(
            total_devices=totals[0], online_count=totals[1], offline_count=totals[2],
            by_type=[DeviceTypeAnalytics(device_type=device_type, online_count=values["online"],
                                         offline_count=values["offline"]) for device_type, values in counts.items()],
            total_alerts=self.session.scalar(select(func.count(AlertRow.id))) or 0,
            alerts_by_device=[DeviceAlertCount(device_id=row.device_id, name=row.name, alert_count=row.alert_count)
                              for row in per_device],
            repeated_alert_devices=[DeviceAlertCount(device_id=row.device_id, name=row.name, alert_count=row.alert_count)
                                    for row in repeated],
            latest_alerts=[LatestDeviceAlert(
                alert_id=row.id, device_id=row.device_id, device_name=row.name, message=row.message,
                timestamp=row.timestamp.replace(tzinfo=timezone.utc) if row.timestamp.tzinfo is None else row.timestamp,
            ) for row in latest],
        )
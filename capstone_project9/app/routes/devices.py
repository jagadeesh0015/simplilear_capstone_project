from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
import structlog

from app.auth import get_current_user, require_admin
from app.db.database import get_session
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse, DeviceCreate, DeviceResponse, DeviceSummary, ProbeResponse, StatusUpdate,
)
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe

router = APIRouter()
logger = structlog.get_logger("netpulse")


def get_service(session: Session = Depends(get_session, scope="function")) -> DeviceService:
    return DeviceService(SQLAlchemyDeviceRepository(session))


def require_device(device_id: str, device_service: DeviceService = Depends(get_service)) -> None:
    device_service.get(device_id)


@router.post(
    "/devices", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
    responses={409: {"description": "Device ID already exists"}},
)
def register_device(device: DeviceCreate, device_service: DeviceService = Depends(get_service)):
    logger.info("device_registration_requested", device_id=safe_device_id(device.device_id))
    return device_service.register(device)


@router.get("/devices", response_model=list[DeviceResponse], dependencies=[Depends(get_current_user)])
def list_devices(
    device_status: Literal["online", "offline"] | None = Query(None, alias="status"),
    device_type: Literal["router", "switch", "server"] | None = None,
    search: str | None = None,
    limit: int | None = Query(None, ge=1, le=100),
    offset: int | None = Query(None, ge=0),
    device_service: DeviceService = Depends(get_service),
):
    return device_service.list(device_status, device_type, search, limit, offset)


@router.get("/devices/summary", response_model=DeviceSummary, dependencies=[Depends(get_current_user)])
def get_device_summary(device_service: DeviceService = Depends(get_service)):
    return device_service.get_device_summary()


@router.get(
    "/devices/{device_id}", response_model=DeviceResponse,
    dependencies=[Depends(get_current_user)],
    responses={404: {"description": "Device not found"}},
)
def get_device(device_id: str, device_service: DeviceService = Depends(get_service)):
    return device_service.get(device_id)


@router.get(
    "/devices/{device_id}/probe", response_model=ProbeResponse,
    dependencies=[Depends(get_current_user)],
    responses={404: {"description": "Device not found"}},
)
async def probe_device(device_id: str, device_exists: None = Depends(require_device)):
    return await simulate_device_probe(device_id)


@router.patch(
    "/devices/{device_id}/status", response_model=DeviceResponse,
    dependencies=[Depends(require_admin)],
    responses={404: {"description": "Device not found"}},
)
def update_device_status(
    device_id: str, update: StatusUpdate, device_service: DeviceService = Depends(get_service)
):
    return device_service.update_status(device_id, update)


@router.get("/alerts", response_model=list[AlertResponse], dependencies=[Depends(get_current_user)])
def list_alerts(device_service: DeviceService = Depends(get_service)):
    return device_service.list_alerts()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
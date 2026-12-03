from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import structlog

from app.db import models
from app.db.database import Base, engine
from app.config import CORS_ORIGINS
from app.logging_config import configure_logging, safe_device_id
from app.middleware.request_id import RequestIDMiddleware
from app.routes.analytics import router as analytics_router
from app.routes.auth import router as auth_router
from app.routes.devices import router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError

@asynccontextmanager
async def lifespan(app: FastAPI):
	configure_logging()
	Base.metadata.create_all(bind=engine)
	yield


app = FastAPI(title="NetPulse", description="A device-monitoring API with SQLite storage.", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=False,
	allow_methods=['GET', 'POST', 'PATCH', 'OPTIONS'],
	allow_headers=['Authorization', 'Content-Type', 'X-Request-ID'], expose_headers=['X-Request-ID'])
app.add_middleware(RequestIDMiddleware)
app.include_router(router)
app.include_router(analytics_router)
app.include_router(auth_router)
logger = structlog.get_logger("netpulse")


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, error: RequestValidationError):
	if request.url.path == '/auth/login':
		return JSONResponse(status_code=422, content={'detail': 'Invalid login request'})
	return JSONResponse(status_code=422, content={'detail': [
		{key: item[key] for key in ('type', 'loc', 'msg') if key in item}
		for item in error.errors()
	]})


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(request: Request, error: DeviceAlreadyExistsError):
	logger.warning("device_error", error_type="DeviceAlreadyExistsError", device_id=safe_device_id(str(error)))
	return JSONResponse(status_code=409, content={"detail": "Device ID already exists"})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(request: Request, error: DeviceNotFoundError):
	logger.warning("device_error", error_type="DeviceNotFoundError", device_id=safe_device_id(str(error)))
	return JSONResponse(status_code=404, content={"detail": "Device not found"})
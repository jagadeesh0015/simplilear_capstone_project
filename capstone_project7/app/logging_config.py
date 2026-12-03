import logging
import os
import re
import sys
import traceback

import structlog

SENSITIVE_FIELDS = {"password", "token", "api_key", "authorization", "secret"}
SAFE_IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")


def safe_device_id(device_id: str) -> str:
    return device_id if SAFE_IDENTIFIER.fullmatch(device_id) else "[invalid]"


def redact_sensitive_fields(logger, method_name, event_dict):
    for key in event_dict:
        if isinstance(key, str) and key.lower() in SENSITIVE_FIELDS:
            event_dict[key] = "***"
    return event_dict


def safe_exception_trace(logger, method_name, event_dict):
    if event_dict.pop("exc_info", None):
        trace = sys.exc_info()[2]
        if trace is not None:
            event_dict["traceback"] = [
                f"{os.path.basename(frame.filename)}:{frame.lineno} in {frame.name}"
                for frame in traceback.extract_tb(trace)
            ]
    return event_dict


def configure_logging() -> None:
    logger = logging.getLogger("netpulse")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not any(getattr(handler, "_netpulse_handler", False) for handler in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        handler._netpulse_handler = True
        logger.addHandler(handler)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            safe_exception_trace,
            redact_sensitive_fields,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )
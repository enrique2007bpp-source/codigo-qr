import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import request, session

from .security import client_ip


def configure_audit_logger(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("inventory_audit")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=10)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)

    return logger


def audit_event(action: str, outcome: str, **extra) -> None:
    logger = logging.getLogger("inventory_audit")
    event = {
        "action": action,
        "outcome": outcome,
        "ip": client_ip(),
        "path": request.path,
        "method": request.method,
        "username": session.get("username"),
        **extra,
    }
    logger.info(json.dumps(event, sort_keys=True))

"""Structured logging configuration for ResumeForge."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler


class JsonFormatter(logging.Formatter):
    """Format log records as JSON lines for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj: dict = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "module": record.module,
            "message": record.getMessage(),
        }
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        if hasattr(record, "extra") and record.extra:
            log_obj["extra"] = record.extra
        # Merge any ad-hoc extra attributes (e.g. from log.info("msg", extra={...}))
        for k, v in record.__dict__.items():
            if k not in ("name", "msg", "args", "created", "filename", "funcName",
                         "levelname", "levelno", "lineno", "module", "msecs",
                         "pathname", "process", "processName", "relativeCreated",
                         "stack_info", "exc_info", "exc_text", "thread", "threadName",
                         "message", "taskName") and v is not None:
                log_obj[k] = v
        return json.dumps(log_obj, default=str)


def setup_logging() -> None:
    """Configure structured logging: stdout (human) + rotating file (JSON)."""
    from app.config import get_settings
    settings = get_settings()
    settings.ensure_dirs()
    log_dir = settings.data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    level_name = (settings.log_level or "INFO").upper()
    root_level = getattr(logging, level_name, logging.INFO)

    root = logging.getLogger()
    root.setLevel(root_level)
    for h in root.handlers[:]:
        root.removeHandler(h)

    # Stdout: human-readable for terminal
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setLevel(root_level)
    stdout_handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )
    root.addHandler(stdout_handler)

    # Rotating file: JSON for diagnostics
    file_handler = RotatingFileHandler(
        log_dir / "resumeforge.log",
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(root_level)
    file_handler.setFormatter(JsonFormatter())
    root.addHandler(file_handler)

    # Verbose diagnostics for generation path when DEBUG
    if root_level <= logging.DEBUG:
        logging.getLogger("resumeforge.generation").setLevel(logging.DEBUG)
        logging.getLogger("resumeforge.baseline_comparison").setLevel(logging.DEBUG)
        logging.getLogger("resumeforge.llm").setLevel(logging.DEBUG)
        logging.getLogger("resumeforge.json_extract").setLevel(logging.DEBUG)

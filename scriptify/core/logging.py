"""
Scriptify Structured Logging Module.
"""

from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import sys
from typing import Any, Dict


class ScriptifyFormatter(logging.Formatter):
    """Clean terminal and file formatter with stage attribution."""

    def format(self, record: logging.LogRecord) -> str:
        stage = getattr(record, "stage", "core")
        timestamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
        prefix = f"[{timestamp}] [{record.levelname:<7}] [{stage}]"
        return f"{prefix} {record.getMessage()}"


def get_logger(name: str = "scriptify", stage: str = "core") -> logging.Logger:
    """Return configured logger with standard formatting."""
    logger = logging.getLogger(name)

    if not logger.handlers:
        logger.setLevel(logging.DEBUG if os.getenv("SCRIPTIFY_DEBUG", "0") == "1" else logging.INFO)
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(ScriptifyFormatter())
        logger.addHandler(ch)

    class StageAdapter(logging.LoggerAdapter):
        def process(self, msg: str, kwargs: Dict[str, Any]) -> tuple:
            kwargs.setdefault("extra", {})["stage"] = self.extra.get("stage", "core")
            return msg, kwargs

    return StageAdapter(logger, {"stage": stage})

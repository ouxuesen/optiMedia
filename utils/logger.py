"""JSON-oriented logging for CLI / GUI stdout."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Any, Optional


def emit(
    event: str,
    *,
    level: str = "info",
    message: str = "",
    **fields: Any,
) -> None:
    """Print one JSON log line to stdout."""
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "event": event,
        "message": message,
        **fields,
    }
    print(json.dumps(payload, ensure_ascii=False), flush=True)


class JsonLogger:
    """Lightweight helper that keeps a run_id on every line."""

    def __init__(self, run_id: Optional[str] = None) -> None:
        self.run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def log(self, event: str, *, level: str = "info", message: str = "", **fields: Any) -> None:
        emit(event, level=level, message=message, run_id=self.run_id, **fields)

    def info(self, event: str, message: str = "", **fields: Any) -> None:
        self.log(event, level="info", message=message, **fields)

    def warn(self, event: str, message: str = "", **fields: Any) -> None:
        self.log(event, level="warn", message=message, **fields)

    def error(self, event: str, message: str = "", **fields: Any) -> None:
        self.log(event, level="error", message=message, **fields)

    def progress(self, current: int, total: int, **fields: Any) -> None:
        self.log(
            "progress",
            level="info",
            message=f"{current}/{total}",
            current=current,
            total=total,
            percent=round(100.0 * current / total, 2) if total else 0.0,
            **fields,
        )

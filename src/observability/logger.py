"""
DataPipeline CLI — Structured Logger

Produces both human-readable (Rich) console output and machine-readable
JSON log files. Every event includes: timestamp, correlation_id, module,
event_type, severity, and message.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from src.common.constants import DEFAULT_LOG_DIR
from src.common.utils import ensure_dir, generate_id, utc_now_iso


# ---------------------------------------------------------------------------
# JSON Log Handler
# ---------------------------------------------------------------------------


class JsonFileHandler(logging.Handler):
    """Writes structured JSON log lines to a file."""

    def __init__(self, log_path: Path) -> None:
        super().__init__()
        ensure_dir(log_path.parent)
        self._path = log_path
        self._fh = open(log_path, "a", encoding="utf-8")  # noqa: SIM115

    def emit(self, record: logging.LogRecord) -> None:
        try:
            entry = {
                "timestamp": utc_now_iso(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
                "module": record.module,
                **getattr(record, "extra", {}),
            }
            self._fh.write(json.dumps(entry) + "\n")
            self._fh.flush()
        except Exception:  # noqa: BLE001
            self.handleError(record)

    def close(self) -> None:
        self._fh.close()
        super().close()


# ---------------------------------------------------------------------------
# Pipeline Logger
# ---------------------------------------------------------------------------


class PipelineLogger:
    """Unified structured logger for the DataPipeline CLI.

    Usage::

        logger = PipelineLogger(module="ingestion", correlation_id="abc-123")
        logger.info("File loaded", rows=1000, path="/data/sales.csv")
        logger.error("Parse failure", exc=exc)
    """

    def __init__(
        self,
        *,
        module: str,
        correlation_id: str = "",
        log_dir: str | Path | None = None,
        json_logs: bool = True,
        console_logs: bool = True,
        level: str = "INFO",
    ) -> None:
        self.module = module
        self.correlation_id = correlation_id or generate_id()

        self._logger = logging.getLogger(f"datapipeline.{module}")
        self._logger.setLevel(getattr(logging, level.upper(), logging.INFO))
        self._logger.handlers.clear()
        self._logger.propagate = False

        if console_logs:
            handler = logging.StreamHandler(sys.stderr)
            handler.setFormatter(
                logging.Formatter(
                    "%(asctime)s [%(levelname)-8s] %(name)s — %(message)s",
                    datefmt="%Y-%m-%dT%H:%M:%S",
                )
            )
            self._logger.addHandler(handler)

        if json_logs:
            log_dir = Path(log_dir or DEFAULT_LOG_DIR)
            log_file = log_dir / "datapipeline.log"
            self._logger.addHandler(JsonFileHandler(log_file))

    def _log(self, level: str, message: str, **kwargs: Any) -> None:
        extra: dict[str, Any] = {
            "correlation_id": self.correlation_id,
            "module": self.module,
            "event_type": kwargs.pop("event_type", "log"),
            **kwargs,
        }
        record = self._logger.makeRecord(
            self._logger.name,
            getattr(logging, level),
            "(pipeline)",
            0,
            message,
            (),
            None,
        )
        record.extra = extra  # type: ignore[attr-defined]
        self._logger.handle(record)

    def debug(self, message: str, **kwargs: Any) -> None:
        self._log("DEBUG", message, **kwargs)

    def info(self, message: str, **kwargs: Any) -> None:
        self._log("INFO", message, **kwargs)

    def warning(self, message: str, **kwargs: Any) -> None:
        self._log("WARNING", message, **kwargs)

    def error(self, message: str, **kwargs: Any) -> None:
        self._log("ERROR", message, **kwargs)

    def critical(self, message: str, **kwargs: Any) -> None:
        self._log("CRITICAL", message, **kwargs)

    def with_correlation(self, correlation_id: str) -> "PipelineLogger":
        """Return a copy of this logger with a new correlation_id."""
        clone = PipelineLogger.__new__(PipelineLogger)
        clone.module = self.module
        clone.correlation_id = correlation_id
        clone._logger = self._logger
        return clone


def get_logger(
    module: str,
    *,
    correlation_id: str = "",
    log_dir: str | Path | None = None,
    console_logs: bool = False,
    json_logs: bool = True,
    level: str = "INFO",
) -> PipelineLogger:
    """Factory for PipelineLogger. Console logs are off by default for sub-layers."""
    return PipelineLogger(
        module=module,
        correlation_id=correlation_id,
        log_dir=log_dir,
        console_logs=console_logs,
        json_logs=json_logs,
        level=level,
    )

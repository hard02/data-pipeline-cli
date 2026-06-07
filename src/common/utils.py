"""
DataPipeline CLI — Utility Functions

Pure helper functions with no application-layer dependencies.
"""

from __future__ import annotations

import hashlib
import os
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# ID & timestamp helpers
# ---------------------------------------------------------------------------


def generate_id() -> str:
    """Generate a new UUID4 string identifier."""
    return str(uuid.uuid4())


def generate_correlation_id() -> str:
    """Alias for generate_id; used to trace a single request across layers."""
    return generate_id()


def utc_now() -> datetime:
    """Return the current UTC time as a naive datetime."""
    return datetime.utcnow()


def utc_now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return utc_now().isoformat() + "Z"


# ---------------------------------------------------------------------------
# Hashing
# ---------------------------------------------------------------------------


def hash_file(file_path: str | Path, *, algorithm: str = "sha256") -> str:
    """Compute a hex-encoded hash of a file's contents.

    Uses chunked reading to support large files without loading into memory.
    """
    h = hashlib.new(algorithm)
    with open(file_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65_536), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_string(value: str, *, algorithm: str = "sha256") -> str:
    """Compute a hex-encoded hash of a UTF-8 string."""
    return hashlib.new(algorithm, value.encode("utf-8")).hexdigest()


def hash_dict(data: dict[str, Any], *, algorithm: str = "sha256") -> str:
    """Compute a deterministic hash of a dictionary by sorting keys."""
    import json
    serialised = json.dumps(data, sort_keys=True, default=str)
    return hash_string(serialised, algorithm=algorithm)


# ---------------------------------------------------------------------------
# File utilities
# ---------------------------------------------------------------------------


def ensure_dir(path: str | Path) -> Path:
    """Create a directory and all parents if they don't exist. Return Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def file_size_bytes(file_path: str | Path) -> int:
    """Return file size in bytes, or 0 if file does not exist."""
    try:
        return Path(file_path).stat().st_size
    except FileNotFoundError:
        return 0


def safe_stem(file_path: str | Path) -> str:
    """Return the file stem (name without extension) as a safe identifier."""
    return Path(file_path).stem


def sanitize_name(name: str) -> str:
    """Replace non-alphanumeric characters with underscores."""
    return re.sub(r"[^a-zA-Z0-9_]", "_", name).strip("_")


# ---------------------------------------------------------------------------
# Type coercion
# ---------------------------------------------------------------------------


def safe_int(value: Any, default: int = 0) -> int:
    """Safely coerce a value to int, returning default on failure."""
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def safe_float(value: Any, default: float = 0.0) -> float:
    """Safely coerce a value to float, returning default on failure."""
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def safe_bool(value: Any, default: bool = False) -> bool:
    """Safely coerce a value to bool. Handles string representations."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1", "on"}
    try:
        return bool(int(value))
    except (ValueError, TypeError):
        return default


# ---------------------------------------------------------------------------
# Duration helpers
# ---------------------------------------------------------------------------


def duration_ms(start: datetime, end: datetime | None = None) -> float:
    """Return elapsed milliseconds between two datetimes."""
    if end is None:
        end = utc_now()
    delta = end - start
    return delta.total_seconds() * 1000.0


def format_duration(ms: float) -> str:
    """Format milliseconds into a human-readable string."""
    if ms < 1_000:
        return f"{ms:.1f}ms"
    s = ms / 1_000.0
    if s < 60:
        return f"{s:.2f}s"
    m = int(s // 60)
    s_rem = s % 60
    return f"{m}m {s_rem:.1f}s"


# ---------------------------------------------------------------------------
# Environment helpers
# ---------------------------------------------------------------------------


def get_actor() -> str:
    """Return the current OS user or a fallback identifier."""
    return os.environ.get("DATAPIPELINE_ACTOR") or os.environ.get("USER") or "unknown"


def get_session_id() -> str:
    """Return the current session ID from env, or generate one."""
    return os.environ.get("DATAPIPELINE_SESSION_ID", generate_id())


# ---------------------------------------------------------------------------
# String formatting
# ---------------------------------------------------------------------------


def truncate(text: str, max_length: int = 80) -> str:
    """Truncate a string to max_length, appending '...' if needed."""
    if len(text) <= max_length:
        return text
    return text[: max_length - 3] + "..."


def format_bytes(n: int) -> str:
    """Format a byte count as a human-readable string."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n //= 1024  # type: ignore[assignment]
    return f"{n:.1f} PB"


def pluralise(count: int, singular: str, plural: str | None = None) -> str:
    """Return the correct singular/plural form."""
    if plural is None:
        plural = singular + "s"
    return singular if count == 1 else plural

"""
DataPipeline CLI — SQLite Database Manager

Bootstrap and manage the local SQLite database for:
- audit_events
- lineage_records
- governance_records
- datasets
- validation_results
- transformation_runs
- reports

All tables are created idempotently; writes are append-only for auditability.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from src.common.constants import DEFAULT_DB_PATH
from src.common.exceptions import DatabaseInitError
from src.common.utils import ensure_dir


# ---------------------------------------------------------------------------
# DDL Statements
# ---------------------------------------------------------------------------

_DDL = """
CREATE TABLE IF NOT EXISTS datasets (
    dataset_id      TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    source_path     TEXT NOT NULL,
    version         TEXT NOT NULL DEFAULT '1.0.0',
    row_count       INTEGER NOT NULL DEFAULT 0,
    column_count    INTEGER NOT NULL DEFAULT 0,
    file_size_bytes INTEGER NOT NULL DEFAULT 0,
    file_hash       TEXT NOT NULL DEFAULT '',
    columns_json    TEXT NOT NULL DEFAULT '[]',
    ingested_at     TEXT NOT NULL,
    ingested_by     TEXT NOT NULL DEFAULT 'system',
    correlation_id  TEXT NOT NULL DEFAULT '',
    tags_json       TEXT NOT NULL DEFAULT '[]',
    metadata_json   TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS audit_events (
    event_id        TEXT PRIMARY KEY,
    timestamp       TEXT NOT NULL,
    actor           TEXT NOT NULL DEFAULT 'system',
    command         TEXT NOT NULL,
    parameters_json TEXT NOT NULL DEFAULT '{}',
    outcome         TEXT NOT NULL,
    duration_ms     REAL NOT NULL DEFAULT 0.0,
    correlation_id  TEXT NOT NULL DEFAULT '',
    session_id      TEXT NOT NULL DEFAULT '',
    error_message   TEXT NOT NULL DEFAULT '',
    error_type      TEXT NOT NULL DEFAULT '',
    stage           TEXT NOT NULL DEFAULT '',
    event_hash      TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_events(timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_actor     ON audit_events(actor);
CREATE INDEX IF NOT EXISTS idx_audit_command   ON audit_events(command);
CREATE INDEX IF NOT EXISTS idx_audit_corr      ON audit_events(correlation_id);

CREATE TABLE IF NOT EXISTS lineage_records (
    lineage_id          TEXT PRIMARY KEY,
    source_dataset_id   TEXT NOT NULL,
    target_dataset_id   TEXT NOT NULL,
    operation           TEXT NOT NULL,
    operation_params_json TEXT NOT NULL DEFAULT '{}',
    executed_by         TEXT NOT NULL DEFAULT 'system',
    executed_at         TEXT NOT NULL,
    correlation_id      TEXT NOT NULL DEFAULT '',
    stage               TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_lineage_source ON lineage_records(source_dataset_id);
CREATE INDEX IF NOT EXISTS idx_lineage_target ON lineage_records(target_dataset_id);
CREATE INDEX IF NOT EXISTS idx_lineage_corr   ON lineage_records(correlation_id);

CREATE TABLE IF NOT EXISTS governance_records (
    governance_id       TEXT PRIMARY KEY,
    dataset_id          TEXT NOT NULL,
    owner               TEXT NOT NULL DEFAULT '',
    steward             TEXT NOT NULL DEFAULT '',
    domain              TEXT NOT NULL DEFAULT '',
    classification      TEXT NOT NULL DEFAULT 'internal',
    lifecycle_state     TEXT NOT NULL DEFAULT 'active',
    tags_json           TEXT NOT NULL DEFAULT '[]',
    compliance_notes    TEXT NOT NULL DEFAULT '',
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    correlation_id      TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_gov_dataset ON governance_records(dataset_id);

CREATE TABLE IF NOT EXISTS validation_results (
    validation_id       TEXT PRIMARY KEY,
    dataset_id          TEXT NOT NULL,
    schema_name         TEXT NOT NULL DEFAULT '',
    passed              INTEGER NOT NULL DEFAULT 0,
    total_rules         INTEGER NOT NULL DEFAULT 0,
    rules_passed        INTEGER NOT NULL DEFAULT 0,
    rules_failed        INTEGER NOT NULL DEFAULT 0,
    quality_json        TEXT NOT NULL DEFAULT '{}',
    rule_results_json   TEXT NOT NULL DEFAULT '[]',
    executed_at         TEXT NOT NULL,
    duration_ms         REAL NOT NULL DEFAULT 0.0,
    correlation_id      TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_val_dataset ON validation_results(dataset_id);

CREATE TABLE IF NOT EXISTS transformation_runs (
    transformation_id   TEXT PRIMARY KEY,
    dataset_id          TEXT NOT NULL,
    input_hash          TEXT NOT NULL DEFAULT '',
    output_hash         TEXT NOT NULL DEFAULT '',
    steps_json          TEXT NOT NULL DEFAULT '[]',
    status              TEXT NOT NULL DEFAULT 'pending',
    started_at          TEXT NOT NULL,
    completed_at        TEXT,
    duration_ms         REAL NOT NULL DEFAULT 0.0,
    correlation_id      TEXT NOT NULL DEFAULT '',
    output_path         TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_transform_dataset ON transformation_runs(dataset_id);

CREATE TABLE IF NOT EXISTS reports (
    report_id       TEXT PRIMARY KEY,
    dataset_id      TEXT NOT NULL,
    report_type     TEXT NOT NULL,
    format          TEXT NOT NULL,
    content_path    TEXT NOT NULL DEFAULT '',
    generated_at    TEXT NOT NULL,
    generated_by    TEXT NOT NULL DEFAULT 'system',
    size_bytes      INTEGER NOT NULL DEFAULT 0,
    correlation_id  TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_reports_dataset ON reports(dataset_id);
CREATE INDEX IF NOT EXISTS idx_reports_type    ON reports(report_type);
"""


# ---------------------------------------------------------------------------
# Database Manager
# ---------------------------------------------------------------------------


class DatabaseManager:
    """Manages SQLite connections and schema bootstrap.

    Usage::

        db = DatabaseManager()
        with db.connection() as conn:
            conn.execute("SELECT 1")
    """

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path or DEFAULT_DB_PATH)
        self._initialised = False

    def initialise(self) -> None:
        """Create the database file and all tables if they don't exist."""
        try:
            ensure_dir(self.db_path.parent)
            with self._connect() as conn:
                conn.executescript(_DDL)
                conn.commit()
            self._initialised = True
        except Exception as exc:
            raise DatabaseInitError(str(self.db_path), reason=str(exc)) from exc

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @contextmanager
    def connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager providing an auto-committing database connection."""
        if not self._initialised:
            self.initialise()
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_db_instance: DatabaseManager | None = None


def get_database(db_path: str | Path | None = None) -> DatabaseManager:
    """Return the module-level DatabaseManager singleton."""
    global _db_instance  # noqa: PLW0603
    if _db_instance is None:
        _db_instance = DatabaseManager(db_path)
    return _db_instance


def reset_database() -> None:
    """Reset the singleton (used in tests)."""
    global _db_instance  # noqa: PLW0603
    _db_instance = None

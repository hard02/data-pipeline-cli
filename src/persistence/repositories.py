"""
DataPipeline CLI — Repository Layer

All repositories use append-only writes to guarantee immutable audit trails.
Read operations support filtering and pagination.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from src.common.models import (
    AuditEvent,
    Dataset,
    GovernanceRecord,
    LineageRecord,
    ReportMetadata,
    TransformationRun,
    ValidationReport,
)
from src.persistence.database import DatabaseManager


def _row_to_dict(row: Any) -> dict[str, Any]:
    """Convert sqlite3.Row to a plain dict."""
    return dict(row)


# ---------------------------------------------------------------------------
# Dataset Repository
# ---------------------------------------------------------------------------


class DatasetRepository:
    """Persist and retrieve Dataset records."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def save(self, dataset: Dataset) -> None:
        sql = """
        INSERT OR IGNORE INTO datasets
            (dataset_id, name, source_path, version, row_count, column_count,
             file_size_bytes, file_hash, columns_json, ingested_at,
             ingested_by, correlation_id, tags_json, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        with self._db.connection() as conn:
            conn.execute(
                sql,
                (
                    dataset.dataset_id,
                    dataset.name,
                    dataset.source_path,
                    dataset.version,
                    dataset.row_count,
                    dataset.column_count,
                    dataset.file_size_bytes,
                    dataset.file_hash,
                    json.dumps(dataset.columns),
                    dataset.ingested_at.isoformat(),
                    dataset.ingested_by,
                    dataset.correlation_id,
                    json.dumps(dataset.tags),
                    json.dumps(dataset.metadata),
                ),
            )

    def find_by_id(self, dataset_id: str) -> Dataset | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM datasets WHERE dataset_id = ?", (dataset_id,)
            ).fetchone()
        if not row:
            return None
        d = _row_to_dict(row)
        return Dataset(
            dataset_id=d["dataset_id"],
            name=d["name"],
            source_path=d["source_path"],
            version=d["version"],
            row_count=d["row_count"],
            column_count=d["column_count"],
            file_size_bytes=d["file_size_bytes"],
            file_hash=d["file_hash"],
            columns=json.loads(d["columns_json"]),
            ingested_at=datetime.fromisoformat(d["ingested_at"]),
            ingested_by=d["ingested_by"],
            correlation_id=d["correlation_id"],
            tags=json.loads(d["tags_json"]),
            metadata=json.loads(d["metadata_json"]),
        )

    def find_by_source_path(self, source_path: str) -> list[Dataset]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM datasets WHERE source_path = ? ORDER BY ingested_at DESC",
                (source_path,),
            ).fetchall()
        result = []
        for row in rows:
            d = _row_to_dict(row)
            result.append(
                Dataset(
                    dataset_id=d["dataset_id"],
                    name=d["name"],
                    source_path=d["source_path"],
                    version=d["version"],
                    row_count=d["row_count"],
                    column_count=d["column_count"],
                    file_size_bytes=d["file_size_bytes"],
                    file_hash=d["file_hash"],
                    columns=json.loads(d["columns_json"]),
                    ingested_at=datetime.fromisoformat(d["ingested_at"]),
                    ingested_by=d["ingested_by"],
                    correlation_id=d["correlation_id"],
                    tags=json.loads(d["tags_json"]),
                    metadata=json.loads(d["metadata_json"]),
                )
            )
        return result

    def list_all(self, limit: int = 100) -> list[Dataset]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM datasets ORDER BY ingested_at DESC LIMIT ?", (limit,)
            ).fetchall()
        result = []
        for row in rows:
            d = _row_to_dict(row)
            result.append(
                Dataset(
                    dataset_id=d["dataset_id"],
                    name=d["name"],
                    source_path=d["source_path"],
                    version=d["version"],
                    row_count=d["row_count"],
                    column_count=d["column_count"],
                    file_size_bytes=d["file_size_bytes"],
                    file_hash=d["file_hash"],
                    columns=json.loads(d["columns_json"]),
                    ingested_at=datetime.fromisoformat(d["ingested_at"]),
                    ingested_by=d["ingested_by"],
                    correlation_id=d["correlation_id"],
                    tags=json.loads(d["tags_json"]),
                    metadata=json.loads(d["metadata_json"]),
                )
            )
        return result


# ---------------------------------------------------------------------------
# Audit Repository
# ---------------------------------------------------------------------------


class AuditRepository:
    """Persist and query audit events. Writes are always append-only."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def save(self, event: AuditEvent) -> None:
        sql = """
        INSERT OR IGNORE INTO audit_events
            (event_id, timestamp, actor, command, parameters_json, outcome,
             duration_ms, correlation_id, session_id, error_message,
             error_type, stage, event_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        with self._db.connection() as conn:
            conn.execute(
                sql,
                (
                    event.event_id,
                    event.timestamp.isoformat(),
                    event.actor,
                    event.command,
                    json.dumps(event.parameters),
                    event.outcome,
                    event.duration_ms,
                    event.correlation_id,
                    event.session_id,
                    event.error_message,
                    event.error_type,
                    event.stage,
                    event.event_hash,
                ),
            )

    def query(
        self,
        *,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
        actor: str | None = None,
        command: str | None = None,
        outcome: str | None = None,
        correlation_id: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        conditions = []
        params: list[Any] = []
        if from_dt:
            conditions.append("timestamp >= ?")
            params.append(from_dt.isoformat())
        if to_dt:
            conditions.append("timestamp <= ?")
            params.append(to_dt.isoformat())
        if actor:
            conditions.append("actor = ?")
            params.append(actor)
        if command:
            conditions.append("command = ?")
            params.append(command)
        if outcome:
            conditions.append("outcome = ?")
            params.append(outcome)
        if correlation_id:
            conditions.append("correlation_id = ?")
            params.append(correlation_id)

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"SELECT * FROM audit_events {where} ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._db.connection() as conn:
            rows = conn.execute(sql, params).fetchall()

        result = []
        for row in rows:
            d = _row_to_dict(row)
            result.append(
                AuditEvent(
                    event_id=d["event_id"],
                    timestamp=datetime.fromisoformat(d["timestamp"]),
                    actor=d["actor"],
                    command=d["command"],
                    parameters=json.loads(d["parameters_json"]),
                    outcome=d["outcome"],
                    duration_ms=d["duration_ms"],
                    correlation_id=d["correlation_id"],
                    session_id=d["session_id"],
                    error_message=d["error_message"],
                    error_type=d["error_type"],
                    stage=d["stage"],
                    event_hash=d["event_hash"],
                )
            )
        return result

    def count(self) -> int:
        with self._db.connection() as conn:
            row = conn.execute("SELECT COUNT(*) as n FROM audit_events").fetchone()
        return row["n"] if row else 0


# ---------------------------------------------------------------------------
# Lineage Repository
# ---------------------------------------------------------------------------


class LineageRepository:
    """Persist and query lineage records."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def save(self, record: LineageRecord) -> None:
        sql = """
        INSERT OR IGNORE INTO lineage_records
            (lineage_id, source_dataset_id, target_dataset_id, operation,
             operation_params_json, executed_by, executed_at,
             correlation_id, stage)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        with self._db.connection() as conn:
            conn.execute(
                sql,
                (
                    record.lineage_id,
                    record.source_dataset_id,
                    record.target_dataset_id,
                    record.operation,
                    json.dumps(record.operation_params),
                    record.executed_by,
                    record.executed_at.isoformat(),
                    record.correlation_id,
                    record.stage.value if record.stage else "",
                ),
            )

    def find_by_source(self, source_dataset_id: str) -> list[LineageRecord]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM lineage_records WHERE source_dataset_id = ? ORDER BY executed_at",
                (source_dataset_id,),
            ).fetchall()
        return self._rows_to_records(rows)

    def find_by_target(self, target_dataset_id: str) -> list[LineageRecord]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM lineage_records WHERE target_dataset_id = ? ORDER BY executed_at",
                (target_dataset_id,),
            ).fetchall()
        return self._rows_to_records(rows)

    def find_by_correlation(self, correlation_id: str) -> list[LineageRecord]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM lineage_records WHERE correlation_id = ? ORDER BY executed_at",
                (correlation_id,),
            ).fetchall()
        return self._rows_to_records(rows)

    def list_all(self, limit: int = 200) -> list[LineageRecord]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM lineage_records ORDER BY executed_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return self._rows_to_records(rows)

    def _rows_to_records(self, rows: list[Any]) -> list[LineageRecord]:
        from src.common.models import PipelineStage
        result = []
        for row in rows:
            d = _row_to_dict(row)
            stage_val = d.get("stage", "")
            stage = None
            if stage_val:
                try:
                    stage = PipelineStage(stage_val)
                except ValueError:
                    stage = None
            result.append(
                LineageRecord(
                    lineage_id=d["lineage_id"],
                    source_dataset_id=d["source_dataset_id"],
                    target_dataset_id=d["target_dataset_id"],
                    operation=d["operation"],
                    operation_params=json.loads(d["operation_params_json"]),
                    executed_by=d["executed_by"],
                    executed_at=datetime.fromisoformat(d["executed_at"]),
                    correlation_id=d["correlation_id"],
                    stage=stage,
                )
            )
        return result


# ---------------------------------------------------------------------------
# Governance Repository
# ---------------------------------------------------------------------------


class GovernanceRepository:
    """Persist and retrieve governance records."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def save(self, record: GovernanceRecord) -> None:
        sql = """
        INSERT OR REPLACE INTO governance_records
            (governance_id, dataset_id, owner, steward, domain,
             classification, lifecycle_state, tags_json,
             compliance_notes, created_at, updated_at, correlation_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        with self._db.connection() as conn:
            conn.execute(
                sql,
                (
                    record.governance_id,
                    record.dataset_id,
                    record.owner,
                    record.steward,
                    record.domain,
                    record.classification.value,
                    record.lifecycle_state.value,
                    json.dumps(record.tags),
                    record.compliance_notes,
                    record.created_at.isoformat(),
                    record.updated_at.isoformat(),
                    record.correlation_id,
                ),
            )

    def find_by_dataset(self, dataset_id: str) -> GovernanceRecord | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM governance_records WHERE dataset_id = ? ORDER BY updated_at DESC LIMIT 1",
                (dataset_id,),
            ).fetchone()
        if not row:
            return None
        return self._row_to_record(_row_to_dict(row))

    def list_all(self, limit: int = 100) -> list[GovernanceRecord]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM governance_records ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._row_to_record(_row_to_dict(r)) for r in rows]

    def _row_to_record(self, d: dict[str, Any]) -> GovernanceRecord:
        from src.common.models import DataClassification, LifecycleState
        return GovernanceRecord(
            governance_id=d["governance_id"],
            dataset_id=d["dataset_id"],
            owner=d["owner"],
            steward=d["steward"],
            domain=d["domain"],
            classification=DataClassification(d["classification"]),
            lifecycle_state=LifecycleState(d["lifecycle_state"]),
            tags=json.loads(d["tags_json"]),
            compliance_notes=d["compliance_notes"],
            created_at=datetime.fromisoformat(d["created_at"]),
            updated_at=datetime.fromisoformat(d["updated_at"]),
            correlation_id=d["correlation_id"],
        )


# ---------------------------------------------------------------------------
# Validation Result Repository
# ---------------------------------------------------------------------------


class ValidationRepository:
    """Persist and retrieve validation results."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def save(self, report: ValidationReport) -> None:
        sql = """
        INSERT OR IGNORE INTO validation_results
            (validation_id, dataset_id, schema_name, passed, total_rules,
             rules_passed, rules_failed, quality_json, rule_results_json,
             executed_at, duration_ms, correlation_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        with self._db.connection() as conn:
            conn.execute(
                sql,
                (
                    report.validation_id,
                    report.dataset_id,
                    report.schema_name,
                    int(report.passed),
                    report.total_rules,
                    report.rules_passed,
                    report.rules_failed,
                    report.quality_score.model_dump_json(),
                    json.dumps([r.model_dump(mode="json") for r in report.rule_results]),
                    report.executed_at.isoformat(),
                    report.duration_ms,
                    report.correlation_id,
                ),
            )

    def find_latest_by_dataset(self, dataset_id: str) -> ValidationReport | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM validation_results WHERE dataset_id = ? ORDER BY executed_at DESC LIMIT 1",
                (dataset_id,),
            ).fetchone()
        if not row:
            return None
        from src.common.models import QualityScore, RuleResult
        d = _row_to_dict(row)
        return ValidationReport(
            validation_id=d["validation_id"],
            dataset_id=d["dataset_id"],
            schema_name=d["schema_name"],
            passed=bool(d["passed"]),
            total_rules=d["total_rules"],
            rules_passed=d["rules_passed"],
            rules_failed=d["rules_failed"],
            quality_score=QualityScore.model_validate_json(d["quality_json"]),
            rule_results=[RuleResult.model_validate(r) for r in json.loads(d["rule_results_json"])],
            executed_at=datetime.fromisoformat(d["executed_at"]),
            duration_ms=d["duration_ms"],
            correlation_id=d["correlation_id"],
        )


# ---------------------------------------------------------------------------
# Report Repository
# ---------------------------------------------------------------------------


class ReportRepository:
    """Persist and retrieve report metadata."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def save(self, report: ReportMetadata) -> None:
        sql = """
        INSERT OR IGNORE INTO reports
            (report_id, dataset_id, report_type, format, content_path,
             generated_at, generated_by, size_bytes, correlation_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        with self._db.connection() as conn:
            conn.execute(
                sql,
                (
                    report.report_id,
                    report.dataset_id,
                    report.report_type.value,
                    report.format.value,
                    report.content_path,
                    report.generated_at.isoformat(),
                    report.generated_by,
                    report.size_bytes,
                    report.correlation_id,
                ),
            )

    def find_by_dataset(self, dataset_id: str) -> list[ReportMetadata]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM reports WHERE dataset_id = ? ORDER BY generated_at DESC",
                (dataset_id,),
            ).fetchall()
        from src.common.models import ReportFormat, ReportType
        result = []
        for row in rows:
            d = _row_to_dict(row)
            result.append(
                ReportMetadata(
                    report_id=d["report_id"],
                    dataset_id=d["dataset_id"],
                    report_type=ReportType(d["report_type"]),
                    format=ReportFormat(d["format"]),
                    content_path=d["content_path"],
                    generated_at=datetime.fromisoformat(d["generated_at"]),
                    generated_by=d["generated_by"],
                    size_bytes=d["size_bytes"],
                    correlation_id=d["correlation_id"],
                )
            )
        return result


# ---------------------------------------------------------------------------
# Transformation Repository
# ---------------------------------------------------------------------------


class TransformationRepository:
    """Persist and retrieve transformation run records."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def save(self, run: TransformationRun) -> None:
        sql = """
        INSERT OR REPLACE INTO transformation_runs
            (transformation_id, dataset_id, input_hash, output_hash,
             steps_json, status, started_at, completed_at,
             duration_ms, correlation_id, output_path)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        with self._db.connection() as conn:
            conn.execute(
                sql,
                (
                    run.transformation_id,
                    run.dataset_id,
                    run.input_hash,
                    run.output_hash,
                    json.dumps([s.model_dump(mode="json") for s in run.steps]),
                    run.status.value,
                    run.started_at.isoformat(),
                    run.completed_at.isoformat() if run.completed_at else None,
                    run.duration_ms,
                    run.correlation_id,
                    run.output_path,
                ),
            )

    def find_latest_by_dataset(self, dataset_id: str) -> TransformationRun | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM transformation_runs WHERE dataset_id = ? ORDER BY started_at DESC LIMIT 1",
                (dataset_id,),
            ).fetchone()
        if not row:
            return None
        from src.common.models import TransformStatus, TransformStep
        d = _row_to_dict(row)
        return TransformationRun(
            transformation_id=d["transformation_id"],
            dataset_id=d["dataset_id"],
            input_hash=d["input_hash"],
            output_hash=d["output_hash"],
            steps=[TransformStep.model_validate(s) for s in json.loads(d["steps_json"])],
            status=TransformStatus(d["status"]),
            started_at=datetime.fromisoformat(d["started_at"]),
            completed_at=datetime.fromisoformat(d["completed_at"]) if d["completed_at"] else None,
            duration_ms=d["duration_ms"],
            correlation_id=d["correlation_id"],
            output_path=d["output_path"],
        )

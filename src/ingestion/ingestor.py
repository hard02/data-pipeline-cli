"""
DataPipeline CLI — Data Ingestor

Orchestrates the full ingestion workflow: reads a CSV file via CSVReader,
constructs a Dataset model, records a GovernanceRecord (when configured),
emits an AuditEvent, and persists everything to the database.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.common.config import AppConfig, IngestionConfig
from src.common.constants import (
    AUDIT_OUTCOME_FAILURE,
    AUDIT_OUTCOME_SUCCESS,
)
from src.common.exceptions import IngestionError
from src.common.models import (
    AuditEvent,
    DataClassification,
    Dataset,
    GovernanceRecord,
    IngestionMetadata,
    LifecycleState,
    PipelineStage,
)
from src.common.utils import duration_ms, generate_id, hash_string, utc_now
from src.ingestion.reader import CSVReader
from src.observability.logger import PipelineLogger
from src.persistence.database import DatabaseManager
from src.persistence.repositories import (
    AuditRepository,
    DatasetRepository,
    GovernanceRepository,
)


class DataIngestor:
    """Orchestrates CSV ingestion end-to-end.

    Responsibilities:
    - Delegate file reading to :class:`~src.ingestion.reader.CSVReader`.
    - Build a :class:`~src.common.models.Dataset` from the ingestion metadata.
    - Persist the Dataset via :class:`~src.persistence.repositories.DatasetRepository`.
    - Optionally create a :class:`~src.common.models.GovernanceRecord` with
      ownership/classification metadata from config.
    - Emit an :class:`~src.common.models.AuditEvent` to
      :class:`~src.persistence.repositories.AuditRepository`.

    Args:
        db: Initialised :class:`~src.persistence.database.DatabaseManager`.
        audit_repo: Repository for writing audit events.
        dataset_repo: Repository for persisting dataset records.
        governance_repo: Repository for persisting governance records.
        logger: Structured pipeline logger.
        config: Application configuration.
    """

    def __init__(
        self,
        db: DatabaseManager,
        audit_repo: AuditRepository,
        dataset_repo: DatasetRepository,
        logger: PipelineLogger,
    ) -> None:
        self._db = db
        self._audit_repo = audit_repo
        self._dataset_repo = dataset_repo
        self._logger = logger

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def ingest(
        self,
        file_path: str | Path,
        config: AppConfig,
        *,
        correlation_id: str = "",
        actor: str = "system",
        dataset_name: str | None = None,
        dataset_version: str = "1.0.0",
        tags: list[str] | None = None,
    ) -> tuple[Dataset, pd.DataFrame]:
        """Read a CSV file and persist its metadata as a Dataset record.

        Args:
            file_path: Path to the CSV file to ingest.
            config: Application configuration.
            correlation_id: Trace identifier for cross-layer correlation.
                A new ID is generated when not provided.
            actor: Identity of the user or process initiating the ingest.
            dataset_name: Logical name for the dataset. Defaults to the file stem.
            dataset_version: Semantic version string for this dataset snapshot.
            tags: Optional list of free-text tags to attach to the dataset.

        Returns:
            A tuple of ``(Dataset, pd.DataFrame)`` — the persisted metadata
            model and the fully loaded DataFrame.

        Raises:
            IngestionError: Wraps any lower-level read or persistence error.
        """
        cid = correlation_id or generate_id()
        path = Path(file_path)
        start = utc_now()

        self._logger.info(
            "Ingestion started",
            file=str(path),
            correlation_id=cid,
            actor=actor,
        )

        ingestion_cfg: IngestionConfig = config.ingestion

        try:
            reader = CSVReader(
                path,
                chunk_size=ingestion_cfg.chunk_size,
                encoding=ingestion_cfg.encoding if ingestion_cfg.encoding != "auto" else None,
                delimiter=ingestion_cfg.delimiter if ingestion_cfg.delimiter != "auto" else None,
                logger=self._logger.with_correlation(cid),
                correlation_id=cid,
            )
            df = reader.read_full()
            meta: IngestionMetadata = reader.metadata  # type: ignore[assignment]

        except Exception as exc:
            elapsed = duration_ms(start)
            self._emit_audit_event(
                command="ingest",
                outcome=AUDIT_OUTCOME_FAILURE,
                actor=actor,
                correlation_id=cid,
                duration_ms=elapsed,
                stage=PipelineStage.INGEST.value,
                error_message=str(exc),
                error_type=type(exc).__name__,
                parameters={"file_path": str(path)},
            )
            raise IngestionError(
                f"Ingestion failed for '{path}': {exc}",
                file_path=str(path),
            ) from exc

        # ------------------------------------------------------------------
        # Build Dataset model
        # ------------------------------------------------------------------
        name = dataset_name or path.stem
        dataset = Dataset(
            dataset_id=generate_id(),
            name=name,
            source_path=str(path.resolve()),
            version=dataset_version,
            row_count=meta.row_count,
            column_count=meta.column_count,
            file_size_bytes=meta.file_size_bytes,
            file_hash=meta.file_hash,
            columns=meta.columns,
            ingested_at=meta.ingested_at,
            ingested_by=actor,
            correlation_id=cid,
            tags=tags or [],
            metadata={
                "encoding": meta.encoding,
                "delimiter": meta.delimiter,
                "duration_ms": round(meta.duration_ms, 3),
                "warnings": meta.warnings,
            },
        )

        # ------------------------------------------------------------------
        # Persist Dataset
        # ------------------------------------------------------------------
        try:
            self._dataset_repo.save(dataset)
        except Exception as exc:
            raise IngestionError(
                f"Failed to persist dataset metadata for '{path}': {exc}",
                file_path=str(path),
            ) from exc
        # ------------------------------------------------------------------
        # Audit event — success
        # ------------------------------------------------------------------
        elapsed = duration_ms(start)
        self._emit_audit_event(
            command="ingest",
            outcome=AUDIT_OUTCOME_SUCCESS,
            actor=actor,
            correlation_id=cid,
            duration_ms=elapsed,
            stage=PipelineStage.INGEST.value,
            error_message="",
            error_type="",
            parameters={
                "file_path": str(path),
                "dataset_id": dataset.dataset_id,
                "dataset_name": name,
                "row_count": meta.row_count,
                "column_count": meta.column_count,
                "file_size_bytes": meta.file_size_bytes,
                "encoding": meta.encoding,
            },
        )

        self._logger.info(
            "Ingestion complete",
            dataset_id=dataset.dataset_id,
            rows=meta.row_count,
            columns=meta.column_count,
            duration_ms=round(elapsed, 2),
            correlation_id=cid,
        )

        return dataset, df

    def _emit_audit_event(
        self,
        *,
        command: str,
        outcome: str,
        actor: str,
        correlation_id: str,
        duration_ms: float,
        stage: str,
        error_message: str,
        error_type: str,
        parameters: dict[str, Any],
    ) -> None:
        """Build and persist an AuditEvent.

        Args:
            command: CLI/pipeline command name (e.g. ``"ingest"``).
            outcome: One of ``"success"``, ``"failure"``, ``"partial"``.
            actor: Initiating identity.
            correlation_id: Trace ID.
            duration_ms: Wall-clock time for the operation.
            stage: Pipeline stage string.
            error_message: Empty on success.
            error_type: Exception class name on failure.
            parameters: Key/value params relevant to the event.
        """
        payload = {**parameters, "command": command, "stage": stage}
        event_hash = hash_string(f"{correlation_id}:{command}:{outcome}", algorithm="sha256")

        event = AuditEvent(
            event_id=generate_id(),
            actor=actor,
            command=command,
            parameters=parameters,
            outcome=outcome,
            duration_ms=round(duration_ms, 3),
            correlation_id=correlation_id,
            session_id="",
            error_message=error_message,
            error_type=error_type,
            stage=stage,
            event_hash=event_hash,
        )

        try:
            self._audit_repo.save(event)
        except Exception as exc:
            self._logger.warning(
                "Failed to persist audit event",
                error=str(exc),
                correlation_id=correlation_id,
            )

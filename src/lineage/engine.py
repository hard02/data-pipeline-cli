"""
DataPipeline CLI — Lineage Engine

Orchestrates recording pipeline-stage lineage edges for a dataset and
provides the high-level get_lineage_graph API consumed by reporting.
"""

from __future__ import annotations

from typing import Any

from src.common.config import AppConfig
from src.common.models import Dataset, LineageRecord, PipelineStage
from src.common.utils import generate_id, utc_now, duration_ms
from src.observability.logger import PipelineLogger
from src.persistence.database import DatabaseManager
from src.persistence.repositories import AuditRepository, LineageRepository
from src.lineage.tracker import LineageTracker
from src.lineage.graph import LineageGraph


# Ordered pipeline stage progression used for sequential edge recording
_STAGE_SEQUENCE: list[str] = [
    PipelineStage.INGEST.value,
    PipelineStage.VALIDATE.value,
    PipelineStage.TRANSFORM.value,
    PipelineStage.ANOMALY_DETECT.value,
    PipelineStage.GOVERNANCE.value,
    PipelineStage.LINEAGE.value,
    PipelineStage.REPORT.value,
]


class LineageEngine:
    """Orchestrates lineage recording for complete pipeline runs.

    Iterates over the ordered list of completed pipeline stages and records
    sequential source→target lineage edges. Each stage produces its own
    dataset node (represented as a derived dataset ID). Also records an
    audit event once all edges are persisted.

    Args:
        config: Application configuration instance.
        db: Initialised DatabaseManager.
        logger: Structured logger instance.
    """

    def __init__(
        self,
        config: AppConfig,
        db: DatabaseManager,
        logger: PipelineLogger,
    ) -> None:
        self._config = config
        self._db = db
        self._logger = logger
        lineage_repo = LineageRepository(db)
        self._tracker = LineageTracker(lineage_repo, logger)
        self._lineage_repo = lineage_repo
        self._audit_repo = AuditRepository(db)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def record_pipeline_lineage(
        self,
        dataset: Dataset,
        stages_completed: list[str],
        correlation_id: str,
    ) -> list[LineageRecord]:
        """Record lineage edges for each consecutive stage of a pipeline run.

        For every adjacent pair in the ordered stage sequence that both appear
        in *stages_completed*, a lineage edge is recorded connecting the
        source stage's dataset node to the target stage's dataset node.
        The initial source is always the raw ingested dataset.

        Args:
            dataset: The original ingested dataset.
            stages_completed: Stage name strings that completed successfully.
            correlation_id: Trace identifier for this pipeline run.

        Returns:
            List of LineageRecord instances that were persisted.
        """
        start = utc_now()
        completed_set = set(stages_completed)

        # Filter to the ordered subsequence of stages that completed
        ordered = [s for s in _STAGE_SEQUENCE if s in completed_set]

        records: list[LineageRecord] = []
        if not ordered:
            self._logger.warning(
                "No completed stages provided; no lineage edges recorded",
                dataset_id=dataset.dataset_id,
            )
            return records

        # The very first source is the ingested dataset node itself
        source_id = dataset.dataset_id

        for i, stage in enumerate(ordered):
            # Each stage produces a derived node ID deterministic from run context
            if i == 0 and stage == PipelineStage.INGEST.value:
                # Ingest stage: source and target are the same root dataset
                target_id = dataset.dataset_id
            else:
                # Create a virtual node ID for the stage's output
                target_id = _stage_node_id(dataset.dataset_id, stage, correlation_id)

            if source_id == target_id and i == 0:
                # For the first stage only advance source for next iteration
                # without recording a self-edge
                source_id = target_id
                continue

            edge = self._tracker.record_edge(
                source_id=source_id,
                target_id=target_id,
                operation=stage,
                params={
                    "dataset_name": dataset.name,
                    "correlation_id": correlation_id,
                    "stage_index": i,
                },
                executed_by="system",
                correlation_id=correlation_id,
                stage=stage,
            )
            records.append(edge)
            source_id = target_id

        elapsed = duration_ms(start)
        self._record_audit(
            dataset=dataset,
            records=records,
            correlation_id=correlation_id,
            duration_ms_val=elapsed,
        )

        self._logger.info(
            "Pipeline lineage recorded",
            dataset_id=dataset.dataset_id,
            edges=len(records),
            stages=ordered,
            duration_ms=elapsed,
        )
        return records

    def get_lineage_graph(self, dataset_id: str) -> LineageGraph:
        """Build and return a LineageGraph for a dataset.

        Loads the full lineage chain via LineageTracker and constructs an
        in-memory graph for rendering and analysis.

        Args:
            dataset_id: UUID of the dataset whose lineage graph is needed.

        Returns:
            A LineageGraph populated with all reachable edges.
        """
        records = self._tracker.get_lineage_chain(dataset_id)
        graph = LineageGraph(records)
        self._logger.info(
            "Lineage graph built",
            dataset_id=dataset_id,
            nodes=len(graph.get_nodes()),
            edges=len(graph.get_edges()),
            depth=graph.get_depth(),
        )
        return graph

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _record_audit(
        self,
        *,
        dataset: Dataset,
        records: list[LineageRecord],
        correlation_id: str,
        duration_ms_val: float,
    ) -> None:
        """Write an AuditEvent for the lineage recording action."""
        from src.common.models import AuditEvent
        import hashlib

        event_id = generate_id()
        ts = utc_now()
        actor = "system"
        command = "lineage.record"
        outcome = "success"

        raw = f"{event_id}{ts.isoformat()}{actor}{command}{outcome}"
        event_hash = hashlib.sha256(raw.encode()).hexdigest()

        event = AuditEvent(
            event_id=event_id,
            timestamp=ts,
            actor=actor,
            command=command,
            parameters={
                "dataset_id": dataset.dataset_id,
                "edge_count": len(records),
                "lineage_ids": [r.lineage_id for r in records],
            },
            outcome=outcome,
            duration_ms=duration_ms_val,
            correlation_id=correlation_id,
            stage="lineage",
            event_hash=event_hash,
        )
        try:
            self._audit_repo.save(event)
        except Exception as exc:
            self._logger.warning(
                "Failed to record lineage audit event",
                error=str(exc),
                event_id=event_id,
            )


def _stage_node_id(dataset_id: str, stage: str, correlation_id: str) -> str:
    """Generate a deterministic virtual node ID for a pipeline stage output.

    Uses a SHA-256 hash of the dataset_id + stage + correlation_id truncated
    to 32 characters, formatted as a pseudo-UUID-like string.
    """
    import hashlib
    raw = f"{dataset_id}:{stage}:{correlation_id}"
    h = hashlib.sha256(raw.encode()).hexdigest()
    # Format as UUID-like string: 8-4-4-4-12
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"

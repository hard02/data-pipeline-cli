"""
DataPipeline CLI — Lineage Tracker

Records individual lineage edges (source → target dataset transitions) and
provides upstream/downstream traversal through the LineageRepository.
"""

from __future__ import annotations

from typing import Any

from src.common.models import LineageRecord, PipelineStage
from src.common.utils import generate_id, utc_now
from src.observability.logger import PipelineLogger
from src.persistence.repositories import LineageRepository


class LineageTracker:
    """Records and retrieves dataset lineage edges.

    Each lineage edge represents a transformation or operation that produced
    a target dataset from a source dataset. Multiple edges can be chained to
    build a full provenance trail from root to leaf.

    Args:
        lineage_repo: Repository providing LineageRecord persistence.
        logger: Structured logger instance.
    """

    def __init__(self, lineage_repo: LineageRepository, logger: PipelineLogger) -> None:
        self._repo = lineage_repo
        self._logger = logger

    def record_edge(
        self,
        source_id: str,
        target_id: str,
        operation: str,
        params: dict[str, Any],
        executed_by: str,
        correlation_id: str,
        stage: str,
    ) -> LineageRecord:
        """Record a single lineage edge between source and target datasets.

        Args:
            source_id: UUID of the source (input) dataset.
            target_id: UUID of the target (output) dataset.
            operation: Descriptive operation name (e.g. "ingest", "transform").
            params: Arbitrary parameters describing how the operation was done.
            executed_by: Actor/system that executed the operation.
            correlation_id: Trace identifier for the pipeline run.
            stage: Pipeline stage name string; mapped to PipelineStage enum if valid.

        Returns:
            The persisted LineageRecord.
        """
        stage_enum: PipelineStage | None = None
        try:
            stage_enum = PipelineStage(stage.lower())
        except ValueError:
            stage_enum = None

        record = LineageRecord(
            lineage_id=generate_id(),
            source_dataset_id=source_id,
            target_dataset_id=target_id,
            operation=operation,
            operation_params=dict(params),
            executed_by=executed_by,
            executed_at=utc_now(),
            correlation_id=correlation_id,
            stage=stage_enum,
        )
        self._repo.save(record)
        self._logger.info(
            "Lineage edge recorded",
            source_id=source_id,
            target_id=target_id,
            operation=operation,
            stage=stage,
            lineage_id=record.lineage_id,
        )
        return record

    def get_upstream(self, dataset_id: str) -> list[LineageRecord]:
        """Return all lineage records where the given dataset is the target.

        This yields all edges that *produced* the dataset — its direct parents.

        Args:
            dataset_id: UUID of the target dataset.

        Returns:
            List of LineageRecord instances ordered by executed_at ascending.
        """
        records = self._repo.find_by_target(dataset_id)
        self._logger.debug(
            "Upstream lineage retrieved",
            dataset_id=dataset_id,
            count=len(records),
        )
        return records

    def get_downstream(self, dataset_id: str) -> list[LineageRecord]:
        """Return all lineage records where the given dataset is the source.

        This yields all edges that were *derived from* the dataset — its direct
        children.

        Args:
            dataset_id: UUID of the source dataset.

        Returns:
            List of LineageRecord instances ordered by executed_at ascending.
        """
        records = self._repo.find_by_source(dataset_id)
        self._logger.debug(
            "Downstream lineage retrieved",
            dataset_id=dataset_id,
            count=len(records),
        )
        return records

    def get_lineage_chain(self, dataset_id: str) -> list[LineageRecord]:
        """Traverse the full lineage chain from root to the given dataset.

        Performs a breadth-first traversal upward (following upstream edges)
        until no more parent edges are found, then combines with any downstream
        edges from the starting node, yielding a flat de-duplicated list of all
        reachable edges in chronological order.

        Args:
            dataset_id: UUID of the dataset whose full chain is desired.

        Returns:
            Deduplicated list of LineageRecord instances spanning the full chain.
        """
        seen_ids: set[str] = set()
        chain: list[LineageRecord] = []

        # BFS upward from dataset_id
        frontier = [dataset_id]
        while frontier:
            current = frontier.pop(0)
            upstream = self._repo.find_by_target(current)
            for rec in upstream:
                if rec.lineage_id not in seen_ids:
                    seen_ids.add(rec.lineage_id)
                    chain.append(rec)
                    # Follow the source upward
                    if rec.source_dataset_id not in frontier:
                        frontier.append(rec.source_dataset_id)

        # Include downstream from the starting node
        downstream = self._repo.find_by_source(dataset_id)
        for rec in downstream:
            if rec.lineage_id not in seen_ids:
                seen_ids.add(rec.lineage_id)
                chain.append(rec)

        # Sort chronologically
        chain.sort(key=lambda r: r.executed_at)

        self._logger.info(
            "Full lineage chain retrieved",
            dataset_id=dataset_id,
            edge_count=len(chain),
        )
        return chain

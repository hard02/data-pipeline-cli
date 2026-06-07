"""
DataPipeline CLI — Audit Engine

High-level service for recording, querying, and verifying audit events.
Wraps AuditRepository with domain logic for summaries and integrity checking.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any

from src.common.config import AppConfig
from src.common.models import AuditEvent
from src.common.utils import generate_id, utc_now, get_actor, get_session_id
from src.observability.logger import PipelineLogger
from src.persistence.database import DatabaseManager
from src.persistence.repositories import AuditRepository
from src.audit.event import AuditEventBuilder


class AuditEngine:
    """Records, queries, and verifies pipeline audit events.

    Provides a clean service layer over AuditRepository with built-in
    integrity verification using the SHA-256 event hash computed by
    AuditEventBuilder.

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
        self._repo = AuditRepository(db)

    # ------------------------------------------------------------------
    # Recording
    # ------------------------------------------------------------------

    def record(
        self,
        command: str,
        outcome: str,
        duration_ms: float,
        correlation_id: str,
        session_id: str = "",
        stage: str = "",
        actor: str = "",
        **params: Any,
    ) -> AuditEvent:
        """Build and persist a single audit event.

        Args:
            command: Dot-namespaced command name (e.g. "ingest.run").
            outcome: One of "success", "failure", or "partial".
            duration_ms: Elapsed time in milliseconds.
            correlation_id: Trace ID linking to the pipeline run.
            session_id: Optional CLI session identifier.
            stage: Optional pipeline stage name.
            actor: Optional actor name; falls back to OS user.
            **params: Arbitrary parameters to include in event.parameters.

        Returns:
            The persisted AuditEvent.
        """
        resolved_actor = actor or get_actor()
        resolved_session = session_id or get_session_id()

        event = (
            AuditEventBuilder()
            .with_actor(resolved_actor)
            .with_command(command)
            .with_params(**params)
            .with_outcome(outcome)
            .with_duration(duration_ms)
            .with_correlation(correlation_id)
            .with_session(resolved_session)
            .with_stage(stage)
            .build()
        )

        self._repo.save(event)
        self._logger.info(
            "Audit event recorded",
            event_id=event.event_id,
            command=command,
            outcome=outcome,
            stage=stage,
            duration_ms=duration_ms,
        )
        return event

    # ------------------------------------------------------------------
    # Querying
    # ------------------------------------------------------------------

    def query_events(
        self,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
        actor: str | None = None,
        command: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        """Query audit events with optional filters.

        Args:
            from_dt: Start of the time window (inclusive).
            to_dt: End of the time window (inclusive).
            actor: Filter by actor name (exact match).
            command: Filter by command name (exact match).
            limit: Maximum number of events to return.

        Returns:
            List of AuditEvent instances, most recent first.
        """
        events = self._repo.query(
            from_dt=from_dt,
            to_dt=to_dt,
            actor=actor,
            command=command,
            limit=limit,
        )
        self._logger.debug(
            "Audit query executed",
            count=len(events),
            from_dt=from_dt.isoformat() if from_dt else None,
            to_dt=to_dt.isoformat() if to_dt else None,
            actor=actor,
            command=command,
        )
        return events

    def get_summary(self, correlation_id: str) -> dict[str, Any]:
        """Generate an audit summary for a specific pipeline run.

        Retrieves all audit events with the given correlation_id and
        computes aggregate statistics about the run.

        Args:
            correlation_id: Trace ID identifying the pipeline run.

        Returns:
            Dictionary with keys:
                - ``correlation_id`` (str)
                - ``event_count`` (int): Total events for this run.
                - ``outcomes`` (dict): Counts keyed by outcome string.
                - ``commands`` (list[str]): Distinct commands seen.
                - ``total_duration_ms`` (float): Sum of all event durations.
                - ``average_duration_ms`` (float): Mean event duration.
                - ``stages`` (list[str]): Distinct stages seen.
                - ``failure_count`` (int): Events with outcome="failure".
                - ``has_failures`` (bool): True if any failure events exist.
        """
        events = self._repo.query(correlation_id=correlation_id, limit=1000)

        outcomes: dict[str, int] = {}
        total_duration = 0.0
        commands: set[str] = set()
        stages: set[str] = set()
        failures = 0

        for evt in events:
            outcomes[evt.outcome] = outcomes.get(evt.outcome, 0) + 1
            total_duration += evt.duration_ms
            commands.add(evt.command)
            if evt.stage:
                stages.add(evt.stage)
            if evt.outcome == "failure":
                failures += 1

        count = len(events)
        avg_duration = total_duration / count if count > 0 else 0.0

        summary: dict[str, Any] = {
            "correlation_id": correlation_id,
            "event_count": count,
            "outcomes": outcomes,
            "commands": sorted(commands),
            "total_duration_ms": round(total_duration, 2),
            "average_duration_ms": round(avg_duration, 2),
            "stages": sorted(stages),
            "failure_count": failures,
            "has_failures": failures > 0,
        }

        self._logger.debug(
            "Audit summary generated",
            correlation_id=correlation_id,
            event_count=count,
        )
        return summary

    # ------------------------------------------------------------------
    # Integrity verification
    # ------------------------------------------------------------------

    def verify_integrity(self, event: AuditEvent) -> bool:
        """Verify the tamper-detection hash of an audit event.

        Recomputes SHA-256(event_id + timestamp_iso + actor + command + outcome)
        and compares it against the stored event_hash.

        Args:
            event: The AuditEvent to verify.

        Returns:
            True if the computed hash matches the stored hash; False otherwise.
        """
        ts_iso = event.timestamp.isoformat()
        raw = f"{event.event_id}{ts_iso}{event.actor}{event.command}{event.outcome}"
        expected_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        is_valid = expected_hash == event.event_hash

        if not is_valid:
            self._logger.warning(
                "Audit event integrity check FAILED",
                event_id=event.event_id,
                stored_hash=event.event_hash[:16] + "...",
                computed_hash=expected_hash[:16] + "...",
            )
        else:
            self._logger.debug(
                "Audit event integrity check passed",
                event_id=event.event_id,
            )
        return is_valid

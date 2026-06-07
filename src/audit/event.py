"""
DataPipeline CLI — Audit Event Builder

Fluent builder for constructing AuditEvent instances with a tamper-detection
SHA-256 hash computed from core event fields.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any

from src.common.models import AuditEvent
from src.common.utils import generate_id, utc_now


class AuditEventBuilder:
    """Fluent builder for AuditEvent instances.

    Provides a chainable API for constructing well-formed audit events.
    The ``build()`` method finalises the event and computes a SHA-256
    tamper-detection hash from: event_id + timestamp + actor + command + outcome.

    Usage::

        event = (
            AuditEventBuilder()
            .with_actor("hardik")
            .with_command("validate.run")
            .with_params(dataset_id="abc-123", schema="sales")
            .with_outcome("success")
            .with_duration(142.5)
            .with_correlation("corr-xyz")
            .with_session("sess-001")
            .with_stage("validate")
            .build()
        )
    """

    def __init__(self) -> None:
        self._event_id: str = generate_id()
        self._timestamp: datetime = utc_now()
        self._actor: str = "system"
        self._command: str = ""
        self._params: dict[str, Any] = {}
        self._outcome: str = "success"
        self._duration_ms: float = 0.0
        self._correlation_id: str = ""
        self._session_id: str = ""
        self._error_message: str = ""
        self._error_type: str = ""
        self._stage: str = ""

    # ------------------------------------------------------------------
    # Fluent setters
    # ------------------------------------------------------------------

    def with_actor(self, actor: str) -> "AuditEventBuilder":
        """Set the actor (user or system) responsible for the action.

        Args:
            actor: Name or identifier of the actor.

        Returns:
            Self for chaining.
        """
        self._actor = actor
        return self

    def with_command(self, command: str) -> "AuditEventBuilder":
        """Set the command or operation name.

        Args:
            command: Dot-namespaced command string (e.g. "validate.run").

        Returns:
            Self for chaining.
        """
        self._command = command
        return self

    def with_params(self, **params: Any) -> "AuditEventBuilder":
        """Merge keyword parameters into the event parameters dict.

        Args:
            **params: Arbitrary key-value parameters describing the command.

        Returns:
            Self for chaining.
        """
        self._params.update(params)
        return self

    def with_outcome(self, outcome: str) -> "AuditEventBuilder":
        """Set the outcome of the command.

        Args:
            outcome: One of "success", "failure", or "partial".

        Returns:
            Self for chaining.
        """
        self._outcome = outcome
        return self

    def with_duration(self, ms: float) -> "AuditEventBuilder":
        """Set the elapsed duration in milliseconds.

        Args:
            ms: Duration in milliseconds.

        Returns:
            Self for chaining.
        """
        self._duration_ms = ms
        return self

    def with_correlation(self, correlation_id: str) -> "AuditEventBuilder":
        """Set the correlation/trace identifier.

        Args:
            correlation_id: UUID-like string linking this event to a pipeline run.

        Returns:
            Self for chaining.
        """
        self._correlation_id = correlation_id
        return self

    def with_session(self, session_id: str) -> "AuditEventBuilder":
        """Set the CLI session identifier.

        Args:
            session_id: Session UUID or empty string.

        Returns:
            Self for chaining.
        """
        self._session_id = session_id
        return self

    def with_error(self, error_message: str, error_type: str = "") -> "AuditEventBuilder":
        """Set error details on the event.

        Args:
            error_message: Human-readable error description.
            error_type: Exception class name or category string.

        Returns:
            Self for chaining.
        """
        self._error_message = error_message
        self._error_type = error_type
        return self

    def with_stage(self, stage: str) -> "AuditEventBuilder":
        """Set the pipeline stage this event belongs to.

        Args:
            stage: Pipeline stage name (e.g. "validate", "transform").

        Returns:
            Self for chaining.
        """
        self._stage = stage
        return self

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def build(self) -> AuditEvent:
        """Finalise and return the AuditEvent.

        Computes the tamper-detection hash as:
            SHA-256( event_id + timestamp_iso + actor + command + outcome )

        Returns:
            A fully populated, immutable AuditEvent instance.
        """
        ts_iso = self._timestamp.isoformat()
        raw = f"{self._event_id}{ts_iso}{self._actor}{self._command}{self._outcome}"
        event_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

        return AuditEvent(
            event_id=self._event_id,
            timestamp=self._timestamp,
            actor=self._actor,
            command=self._command,
            parameters=dict(self._params),
            outcome=self._outcome,
            duration_ms=self._duration_ms,
            correlation_id=self._correlation_id,
            session_id=self._session_id,
            error_message=self._error_message,
            error_type=self._error_type,
            stage=self._stage,
            event_hash=event_hash,
        )

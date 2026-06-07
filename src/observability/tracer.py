"""
DataPipeline CLI — Lightweight Pipeline Tracer

Tracks start/end timestamps for each pipeline stage as named spans,
allowing post-run tracing and profiling.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from src.common.utils import duration_ms, format_duration, utc_now


@dataclass
class Span:
    """A single traced span (pipeline stage or sub-operation)."""

    name: str
    trace_id: str
    parent_span: str | None = None
    started_at: datetime = field(default_factory=utc_now)
    ended_at: datetime | None = None
    duration_ms: float = 0.0
    attributes: dict[str, Any] = field(default_factory=dict)
    status: str = "running"

    def end(self, *, status: str = "ok", **attributes: Any) -> None:
        self.ended_at = utc_now()
        self.duration_ms = duration_ms(self.started_at, self.ended_at)
        self.status = status
        self.attributes.update(attributes)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "trace_id": self.trace_id,
            "parent_span": self.parent_span,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "duration": format_duration(self.duration_ms),
            "status": self.status,
            "attributes": self.attributes,
        }


class PipelineTracer:
    """Lightweight tracer for pipeline stage spans.

    Usage::

        tracer = PipelineTracer(trace_id="abc-123")
        with tracer.span("ingest") as span:
            span.attributes["rows"] = 1000
        print(tracer.export())
    """

    def __init__(self, trace_id: str) -> None:
        self.trace_id = trace_id
        self._spans: list[Span] = []
        self._stack: list[Span] = []

    class _SpanContext:
        def __init__(self, span: Span, tracer: "PipelineTracer") -> None:
            self._span = span
            self._tracer = tracer

        def __enter__(self) -> Span:
            return self._span

        def __exit__(self, exc_type: Any, exc_val: Any, _tb: Any) -> None:
            status = "error" if exc_type else "ok"
            self._span.end(status=status)
            if self._tracer._stack:
                self._tracer._stack.pop()

    def span(self, name: str, **attributes: Any) -> "_SpanContext":
        """Create and start a new span, returning a context manager."""
        parent = self._stack[-1].name if self._stack else None
        s = Span(
            name=name,
            trace_id=self.trace_id,
            parent_span=parent,
            attributes=attributes,
        )
        self._spans.append(s)
        self._stack.append(s)
        return self._SpanContext(s, self)

    def export(self) -> list[dict[str, Any]]:
        """Export all spans as a list of dicts."""
        return [s.to_dict() for s in self._spans]

    def total_duration_ms(self) -> float:
        """Total wall-clock duration across all root spans."""
        return sum(s.duration_ms for s in self._spans if s.parent_span is None)

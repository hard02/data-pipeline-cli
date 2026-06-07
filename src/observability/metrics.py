"""
DataPipeline CLI — Execution Metrics Collector

Accumulates in-memory metrics during a pipeline run and produces
an ExecutionSummary at the end.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from src.common.utils import duration_ms, format_duration, utc_now


# ---------------------------------------------------------------------------
# Execution Summary
# ---------------------------------------------------------------------------


@dataclass
class StageMetrics:
    """Metrics for a single pipeline stage."""

    stage: str
    started_at: datetime = field(default_factory=utc_now)
    completed_at: datetime | None = None
    duration_ms: float = 0.0
    rows_processed: int = 0
    rules_passed: int = 0
    rules_failed: int = 0
    anomalies_found: int = 0
    errors: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def complete(self, *, error: str = "") -> None:
        self.completed_at = utc_now()
        self.duration_ms = duration_ms(self.started_at, self.completed_at)
        if error:
            self.errors.append(error)


@dataclass
class ExecutionSummary:
    """Complete metrics for a pipeline run."""

    run_id: str
    dataset_name: str
    correlation_id: str
    started_at: datetime
    completed_at: datetime | None = None
    total_duration_ms: float = 0.0
    total_rows: int = 0
    stages: list[StageMetrics] = field(default_factory=list)
    overall_quality_score: float = 0.0
    anomaly_count: int = 0
    report_paths: dict[str, str] = field(default_factory=dict)
    status: str = "unknown"

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "dataset_name": self.dataset_name,
            "correlation_id": self.correlation_id,
            "status": self.status,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "total_duration": format_duration(self.total_duration_ms),
            "total_rows": self.total_rows,
            "overall_quality_score": round(self.overall_quality_score * 100, 1),
            "anomaly_count": self.anomaly_count,
            "stages": [
                {
                    "stage": s.stage,
                    "duration": format_duration(s.duration_ms),
                    "rows_processed": s.rows_processed,
                    "rules_passed": s.rules_passed,
                    "rules_failed": s.rules_failed,
                    "errors": s.errors,
                }
                for s in self.stages
            ],
            "report_paths": self.report_paths,
        }


# ---------------------------------------------------------------------------
# Metrics Collector
# ---------------------------------------------------------------------------


class MetricsCollector:
    """Accumulates metrics across pipeline stages during a run.

    Usage::

        mc = MetricsCollector(run_id="abc", dataset_name="sales", correlation_id="xyz")
        mc.start_stage("ingest")
        mc.record_rows(1000)
        mc.end_stage()
        summary = mc.summarise()
    """

    def __init__(self, *, run_id: str, dataset_name: str, correlation_id: str) -> None:
        self.run_id = run_id
        self.dataset_name = dataset_name
        self.correlation_id = correlation_id
        self._started_at = utc_now()
        self._stages: list[StageMetrics] = []
        self._current: StageMetrics | None = None
        self._total_rows = 0
        self._quality_score = 0.0
        self._anomaly_count = 0
        self._report_paths: dict[str, str] = {}
        self._status = "running"

    def start_stage(self, stage: str) -> None:
        """Begin tracking a new pipeline stage."""
        self._current = StageMetrics(stage=stage)

    def end_stage(self, *, error: str = "") -> None:
        """Finalise the current stage metrics."""
        if self._current:
            self._current.complete(error=error)
            self._stages.append(self._current)
            self._current = None

    def record_rows(self, n: int) -> None:
        """Record the number of rows processed in the current stage."""
        self._total_rows += n
        if self._current:
            self._current.rows_processed += n

    def record_rule(self, *, passed: bool) -> None:
        """Record a single validation rule outcome."""
        if self._current:
            if passed:
                self._current.rules_passed += 1
            else:
                self._current.rules_failed += 1

    def record_anomaly(self) -> None:
        """Record a single anomaly finding."""
        self._anomaly_count += 1
        if self._current:
            self._current.anomalies_found += 1

    def record_quality_score(self, score: float) -> None:
        """Record the overall quality score (0.0–1.0)."""
        self._quality_score = score

    def record_report(self, report_type: str, path: str) -> None:
        """Record a generated report output path."""
        self._report_paths[report_type] = path

    def set_status(self, status: str) -> None:
        self._status = status

    def add_metadata(self, key: str, value: Any) -> None:
        """Attach arbitrary metadata to the current stage."""
        if self._current:
            self._current.metadata[key] = value

    def summarise(self) -> ExecutionSummary:
        """Build and return the complete ExecutionSummary."""
        completed_at = utc_now()
        total_ms = duration_ms(self._started_at, completed_at)
        return ExecutionSummary(
            run_id=self.run_id,
            dataset_name=self.dataset_name,
            correlation_id=self.correlation_id,
            started_at=self._started_at,
            completed_at=completed_at,
            total_duration_ms=total_ms,
            total_rows=self._total_rows,
            stages=list(self._stages),
            overall_quality_score=self._quality_score,
            anomaly_count=self._anomaly_count,
            report_paths=self._report_paths,
            status=self._status,
        )

"""
DataPipeline CLI — Anomaly Detection Engine

Orchestrates all enabled anomaly detectors against a DataFrame, aggregates
their findings into an :class:`~src.common.models.AnomalyReport`, records
an audit event, and returns the report to the caller.

Usage::

    engine = AnomalyEngine(config, db, logger)
    report = engine.detect(df, dataset, correlation_id)
"""

from __future__ import annotations

from src.common.config import AppConfig
from src.common.models import (
    AnomalyFinding,
    AnomalyReport,
    AuditEvent,
    Dataset,
    Severity,
)
from src.common.utils import duration_ms, generate_id, get_actor, utc_now
from src.observability.logger import PipelineLogger
from src.persistence.database import DatabaseManager
from src.persistence.repositories import AuditRepository
from src.anomaly.registry import AnomalyRegistry

import pandas as pd


class AnomalyEngine:
    """Run all configured anomaly detectors against a DataFrame.

    The engine:
    1. Loads all enabled detector names from ``config.anomaly.enabled_detectors``.
    2. Resolves each name via :class:`~src.anomaly.registry.AnomalyRegistry`.
    3. Executes each detector, collecting :class:`~src.common.models.AnomalyFinding`
       results (errors in a detector are caught and logged, not re-raised).
    4. Aggregates finding counts by severity.
    5. Records an :class:`~src.common.models.AuditEvent` via
       :class:`~src.persistence.repositories.AuditRepository`.
    6. Returns an :class:`~src.common.models.AnomalyReport`.

    Args:
        config: Loaded application configuration.
        db: Initialised :class:`~src.persistence.database.DatabaseManager`.
        logger: Bound :class:`~src.observability.logger.PipelineLogger`.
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
        self._registry = AnomalyRegistry.get_instance()
        self._audit_repo = AuditRepository(db)

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def detect(
        self,
        df: pd.DataFrame,
        dataset: Dataset,
        correlation_id: str,
    ) -> AnomalyReport:
        """Execute all enabled detectors and return an aggregated report.

        Args:
            df: The DataFrame to analyse.
            dataset: Metadata for the dataset under analysis.
            correlation_id: Correlation identifier for the pipeline run.

        Returns:
            :class:`~src.common.models.AnomalyReport` with all findings and
            aggregated severity counts.
        """
        report_id = generate_id()
        started = utc_now()
        log = self._logger.with_correlation(correlation_id)
        anomaly_config = self._config.anomaly
        enabled: list[str] = anomaly_config.enabled_detectors

        log.info(
            "Anomaly detection started",
            report_id=report_id,
            dataset_id=dataset.dataset_id,
            enabled_detectors=enabled,
            total_rows=len(df),
        )

        all_findings: list[AnomalyFinding] = []

        for detector_name in enabled:
            if not self._registry.has(detector_name):
                log.warning(
                    f"Detector '{detector_name}' is not registered — skipping.",
                    detector=detector_name,
                )
                continue

            log.debug(f"Running detector: {detector_name}", detector=detector_name)
            try:
                detector_cls = self._registry.get(detector_name)
                detector_inst = detector_cls()
                findings = detector_inst.detect(df, anomaly_config)
                all_findings.extend(findings)
                log.info(
                    f"Detector '{detector_name}' completed",
                    detector=detector_name,
                    findings_count=len(findings),
                )
            except Exception as exc:  # noqa: BLE001
                log.error(
                    f"Detector '{detector_name}' raised an unexpected error",
                    detector=detector_name,
                    error=str(exc),
                )
                # Continue with the remaining detectors — never abort the run

        # Aggregate counts
        critical_count = sum(1 for f in all_findings if f.severity == Severity.CRITICAL)
        error_count = sum(1 for f in all_findings if f.severity == Severity.ERROR)
        warning_count = sum(1 for f in all_findings if f.severity == Severity.WARNING)

        completed_at = utc_now()
        elapsed_ms = duration_ms(started, completed_at)

        report = AnomalyReport(
            report_id=report_id,
            dataset_id=dataset.dataset_id,
            findings=all_findings,
            total_findings=len(all_findings),
            critical_count=critical_count,
            error_count=error_count,
            warning_count=warning_count,
            detected_at=started,
            duration_ms=elapsed_ms,
            correlation_id=correlation_id,
        )

        log.info(
            "Anomaly detection completed",
            report_id=report_id,
            total_findings=report.total_findings,
            critical=critical_count,
            error=error_count,
            warning=warning_count,
            duration_ms=elapsed_ms,
        )

        self._record_audit(dataset, report, correlation_id, elapsed_ms)
        return report

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _record_audit(
        self,
        dataset: Dataset,
        report: AnomalyReport,
        correlation_id: str,
        elapsed_ms: float,
    ) -> None:
        """Persist an audit event summarising the detection run.

        Swallows persistence errors and logs them to avoid crashing the
        pipeline on an audit write failure.

        Args:
            dataset: Source dataset metadata.
            report: Completed anomaly report.
            correlation_id: Correlation ID for the pipeline run.
            elapsed_ms: Total duration of the detection run in milliseconds.
        """
        from src.common.utils import hash_dict

        outcome = "success"
        if report.critical_count > 0:
            outcome = "failure"
        elif report.error_count > 0:
            outcome = "partial"

        parameters = {
            "dataset_id": dataset.dataset_id,
            "dataset_name": dataset.name,
            "enabled_detectors": self._config.anomaly.enabled_detectors,
            "total_findings": report.total_findings,
            "critical_count": report.critical_count,
            "error_count": report.error_count,
            "warning_count": report.warning_count,
        }

        event = AuditEvent(
            event_id=generate_id(),
            actor=get_actor(),
            command="anomaly_detect",
            parameters=parameters,
            outcome=outcome,
            duration_ms=elapsed_ms,
            correlation_id=correlation_id,
            stage="anomaly_detect",
        )
        # Compute tamper-detection hash
        event.event_hash = hash_dict(event.model_dump(mode="json"))

        try:
            self._audit_repo.save(event)
        except Exception as exc:  # noqa: BLE001
            self._logger.warning(
                "Failed to persist anomaly audit event",
                error=str(exc),
            )

"""
DataPipeline CLI — Pipeline Orchestrator

Coordinates the full end-to-end pipeline execution:
Ingest → Validate → Transform → Anomaly Detect → Governance → Lineage → Report

Each stage is executed in sequence; failures are caught and classified.
A PipelineResult and ExecutionSummary are produced after every run.
"""

from __future__ import annotations

import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from src.common.config import AppConfig
from src.common.constants import DEFAULT_OUTPUT_DIR, AUDIT_OUTCOME_FAILURE, AUDIT_OUTCOME_SUCCESS
from src.common.exceptions import DataPipelineError
from src.common.models import (
    AnomalyReport,
    Dataset,
    GovernanceRecord,
    LineageRecord,
    PipelineResult,
    PipelineStage,
    PipelineStatus,
    QualityScore,
    ReportFormat,
    ReportMetadata,
    ReportType,
    StageResult,
    TransformationRun,
    ValidationReport,
)
from src.common.utils import generate_id, utc_now, duration_ms, get_actor, get_session_id
from src.observability.logger import PipelineLogger
from src.observability.metrics import ExecutionSummary, MetricsCollector
from src.observability.tracer import PipelineTracer
from src.persistence.database import DatabaseManager
from src.persistence.repositories import (
    AuditRepository,
    DatasetRepository,
    GovernanceRepository,
    LineageRepository,
    ReportRepository,
    TransformationRepository,
    ValidationRepository,
)


class PipelineOrchestrator:
    """Coordinates all pipeline stages from ingestion through reporting.

    Usage::

        config = load_config()
        db = get_database()
        db.initialise()
        orch = PipelineOrchestrator(config=config, db=db)
        result = orch.run(
            file_path="data/sales.csv",
            owner="data-team",
            steward="analytics",
        )
    """

    def __init__(
        self,
        *,
        config: AppConfig,
        db: DatabaseManager,
        logger: PipelineLogger | None = None,
        skip_steps: list[str] | None = None,
    ) -> None:
        self.config = config
        self.db = db
        self.skip_steps: set[str] = set(skip_steps or [])
        self._logger = logger or PipelineLogger(module="pipeline", console_logs=True)

        # Repositories
        self._dataset_repo = DatasetRepository(db)
        self._audit_repo = AuditRepository(db)
        self._lineage_repo = LineageRepository(db)
        self._gov_repo = GovernanceRepository(db)
        self._val_repo = ValidationRepository(db)
        self._transform_repo = TransformationRepository(db)
        self._report_repo = ReportRepository(db)

    def run(
        self,
        file_path: str,
        *,
        schema_path: str | None = None,
        owner: str = "",
        steward: str = "",
        domain: str = "",
        classification: str = "internal",
        report_types: list[str] | None = None,
        report_formats: list[str] | None = None,
        correlation_id: str | None = None,
    ) -> tuple[PipelineResult, ExecutionSummary]:
        """Execute the full pipeline for the given CSV file.

        Args:
            file_path: Path to the CSV dataset.
            schema_path: Optional path to schema YAML.
            owner: Dataset owner identifier.
            steward: Data steward identifier.
            domain: Business domain tag.
            classification: Data classification level.
            report_types: List of report types to generate ('quality', 'governance', 'audit', 'lineage').
            report_formats: List of output formats ('json', 'markdown', 'html', 'csv').
            correlation_id: Optional pre-set correlation ID for tracing.

        Returns:
            Tuple of (PipelineResult, ExecutionSummary).
        """
        correlation_id = correlation_id or generate_id()
        session_id = get_session_id()
        actor = get_actor()
        run_id = generate_id()
        started_at = utc_now()

        report_types = report_types or self.config.output.report_types or ["quality", "governance"]
        report_formats = report_formats or self.config.output.formats or ["json", "markdown"]

        logger = self._logger.with_correlation(correlation_id)
        tracer = PipelineTracer(trace_id=correlation_id)
        metrics = MetricsCollector(
            run_id=run_id,
            dataset_name=Path(file_path).stem,
            correlation_id=correlation_id,
        )

        stages: list[StageResult] = []
        dataset: Dataset | None = None
        df: pd.DataFrame | None = None
        val_report: ValidationReport | None = None
        transform_run: TransformationRun | None = None
        anomaly_report: AnomalyReport | None = None
        gov_record: GovernanceRecord | None = None
        lineage_records: list[LineageRecord] = []
        report_paths: dict[str, str] = {}

        logger.info("Pipeline run started", file=file_path, run_id=run_id)

        # ------------------------------------------------------------------ #
        # Stage 1 — Ingest                                                    #
        # ------------------------------------------------------------------ #
        if PipelineStage.INGEST.value not in self.skip_steps:
            stage_result, dataset, df = self._run_ingest(
                file_path=file_path,
                correlation_id=correlation_id,
                session_id=session_id,
                actor=actor,
                logger=logger,
                tracer=tracer,
                metrics=metrics,
            )
            stages.append(stage_result)
            if stage_result.status == PipelineStatus.FAILED:
                return self._fail_early(
                    run_id=run_id,
                    dataset_name=Path(file_path).stem,
                    correlation_id=correlation_id,
                    started_at=started_at,
                    stages=stages,
                    metrics=metrics,
                    reason=stage_result.error_message,
                )
            metrics.record_rows(dataset.row_count if dataset else 0)  # type: ignore[union-attr]

        # ------------------------------------------------------------------ #
        # Stage 2 — Validate                                                  #
        # ------------------------------------------------------------------ #
        if dataset and df is not None and PipelineStage.VALIDATE.value not in self.skip_steps:
            stage_result, val_report = self._run_validate(
                df=df,
                dataset=dataset,
                schema_path=schema_path,
                correlation_id=correlation_id,
                session_id=session_id,
                actor=actor,
                logger=logger,
                tracer=tracer,
                metrics=metrics,
            )
            stages.append(stage_result)

        # ------------------------------------------------------------------ #
        # Stage 3 — Transform                                                 #
        # ------------------------------------------------------------------ #
        if dataset and df is not None and PipelineStage.TRANSFORM.value not in self.skip_steps:
            steps = self.config.transformation.steps
            if steps:
                stage_result, df, transform_run = self._run_transform(
                    df=df,
                    dataset=dataset,
                    steps=steps,
                    correlation_id=correlation_id,
                    session_id=session_id,
                    actor=actor,
                    logger=logger,
                    tracer=tracer,
                    metrics=metrics,
                )
                stages.append(stage_result)
            else:
                logger.info("No transformation steps configured, skipping transform stage")

        # ------------------------------------------------------------------ #
        # Stage 4 — Anomaly Detection                                         #
        # ------------------------------------------------------------------ #
        if dataset and df is not None and PipelineStage.ANOMALY_DETECT.value not in self.skip_steps:
            stage_result, anomaly_report = self._run_anomaly(
                df=df,
                dataset=dataset,
                correlation_id=correlation_id,
                session_id=session_id,
                actor=actor,
                logger=logger,
                tracer=tracer,
                metrics=metrics,
            )
            stages.append(stage_result)

        # ------------------------------------------------------------------ #
        # Stage 5 — Governance                                                #
        # ------------------------------------------------------------------ #
        if dataset and PipelineStage.GOVERNANCE.value not in self.skip_steps:
            resolved_owner = owner or self.config.governance.owner
            resolved_steward = steward or self.config.governance.steward
            resolved_domain = domain or self.config.governance.domain
            resolved_class = classification or self.config.governance.classification

            stage_result, gov_record = self._run_governance(
                dataset=dataset,
                owner=resolved_owner,
                steward=resolved_steward,
                domain=resolved_domain,
                classification=resolved_class,
                correlation_id=correlation_id,
                session_id=session_id,
                actor=actor,
                logger=logger,
                tracer=tracer,
                metrics=metrics,
            )
            stages.append(stage_result)

        # ------------------------------------------------------------------ #
        # Stage 6 — Lineage                                                   #
        # ------------------------------------------------------------------ #
        if dataset and PipelineStage.LINEAGE.value not in self.skip_steps:
            completed_stage_names = [s.stage.value for s in stages]
            stage_result, lineage_records = self._run_lineage(
                dataset=dataset,
                stages_completed=completed_stage_names,
                correlation_id=correlation_id,
                session_id=session_id,
                actor=actor,
                logger=logger,
                tracer=tracer,
                metrics=metrics,
            )
            stages.append(stage_result)

        # ------------------------------------------------------------------ #
        # Stage 7 — Reporting                                                 #
        # ------------------------------------------------------------------ #
        if dataset and PipelineStage.REPORT.value not in self.skip_steps:
            audit_events = self._audit_repo.query(correlation_id=correlation_id, limit=500)
            stage_result, report_paths = self._run_reporting(
                dataset=dataset,
                val_report=val_report,
                gov_record=gov_record,
                audit_events=audit_events,
                lineage_records=lineage_records,
                report_types=report_types,
                report_formats=report_formats,
                correlation_id=correlation_id,
                session_id=session_id,
                actor=actor,
                logger=logger,
                tracer=tracer,
                metrics=metrics,
            )
            stages.append(stage_result)
            for rtype, rpath in report_paths.items():
                metrics.record_report(rtype, rpath)

        # ------------------------------------------------------------------ #
        # Build final result                                                  #
        # ------------------------------------------------------------------ #
        completed_at = utc_now()
        total_ms = duration_ms(started_at, completed_at)

        failed_stages = [s for s in stages if s.status == PipelineStatus.FAILED]
        if not failed_stages:
            overall_status = PipelineStatus.SUCCESS
            metrics.set_status("success")
        elif len(failed_stages) < len(stages):
            overall_status = PipelineStatus.PARTIAL
            metrics.set_status("partial")
        else:
            overall_status = PipelineStatus.FAILED
            metrics.set_status("failed")

        quality = val_report.quality_score if val_report else QualityScore()
        metrics.record_quality_score(quality.overall)

        result = PipelineResult(
            run_id=run_id,
            dataset_id=dataset.dataset_id if dataset else "",
            dataset_name=Path(file_path).stem,
            status=overall_status,
            stages=stages,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=total_ms,
            correlation_id=correlation_id,
            quality_score=quality,
            report_paths=report_paths,
            summary=self._build_summary(stages, quality, anomaly_report),
        )

        summary = metrics.summarise()

        # Final audit event
        self._record_audit(
            command="pipeline-run",
            outcome=AUDIT_OUTCOME_SUCCESS if overall_status == PipelineStatus.SUCCESS else AUDIT_OUTCOME_FAILURE,
            duration_ms=total_ms,
            correlation_id=correlation_id,
            session_id=session_id,
            stage="pipeline",
            actor=actor,
            file_path=file_path,
        )

        logger.info(
            "Pipeline run completed",
            status=overall_status.value,
            duration_ms=round(total_ms, 1),
            quality_score=round(quality.overall * 100, 1),
        )

        return result, summary

    # ------------------------------------------------------------------ #
    # Private stage runners                                               #
    # ------------------------------------------------------------------ #

    def _run_ingest(
        self,
        *,
        file_path: str,
        correlation_id: str,
        session_id: str,
        actor: str,
        logger: PipelineLogger,
        tracer: PipelineTracer,
        metrics: MetricsCollector,
    ) -> tuple[StageResult, Dataset | None, pd.DataFrame | None]:
        stage_start = utc_now()
        metrics.start_stage(PipelineStage.INGEST.value)
        logger.info("Starting ingestion stage", file=file_path)
        try:
            with tracer.span("ingest", file=file_path):
                from src.ingestion.ingestor import DataIngestor
                ingestor = DataIngestor(
                    db=self.db,
                    audit_repo=self._audit_repo,
                    dataset_repo=self._dataset_repo,
                    logger=logger,
                )
                dataset, df = ingestor.ingest(
                    file_path=file_path,
                    config=self.config,
                    correlation_id=correlation_id,
                    actor=actor,
                )
            metrics.end_stage()
            result = StageResult(
                stage=PipelineStage.INGEST,
                status=PipelineStatus.SUCCESS,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                artifacts={"dataset_id": dataset.dataset_id, "rows": dataset.row_count},
            )
            return result, dataset, df
        except Exception as exc:
            logger.error("Ingestion stage failed", error=str(exc))
            metrics.end_stage(error=str(exc))
            self._record_audit("ingest", AUDIT_OUTCOME_FAILURE, duration_ms(stage_start),
                               correlation_id, session_id, "ingest", actor, error=str(exc))
            result = StageResult(
                stage=PipelineStage.INGEST,
                status=PipelineStatus.FAILED,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                error_message=str(exc),
            )
            return result, None, None

    def _run_validate(
        self,
        *,
        df: pd.DataFrame,
        dataset: Dataset,
        schema_path: str | None,
        correlation_id: str,
        session_id: str,
        actor: str,
        logger: PipelineLogger,
        tracer: PipelineTracer,
        metrics: MetricsCollector,
    ) -> tuple[StageResult, ValidationReport | None]:
        stage_start = utc_now()
        metrics.start_stage(PipelineStage.VALIDATE.value)
        logger.info("Starting validation stage", dataset_id=dataset.dataset_id)
        try:
            with tracer.span("validate"):
                from src.validation.engine import ValidationEngine
                engine = ValidationEngine(config=self.config, db=self.db, logger=logger)
                val_report = engine.validate(
                    df=df,
                    dataset=dataset,
                    schema_path=schema_path,
                    correlation_id=correlation_id,
                )
            for rr in val_report.rule_results:
                metrics.record_rule(passed=rr.passed)
            metrics.end_stage()
            result = StageResult(
                stage=PipelineStage.VALIDATE,
                status=PipelineStatus.SUCCESS,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                artifacts={
                    "passed": val_report.passed,
                    "quality_score": round(val_report.quality_score.overall * 100, 1),
                    "rules_failed": val_report.rules_failed,
                },
            )
            return result, val_report
        except Exception as exc:
            logger.error("Validation stage failed", error=str(exc))
            metrics.end_stage(error=str(exc))
            result = StageResult(
                stage=PipelineStage.VALIDATE,
                status=PipelineStatus.FAILED,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                error_message=str(exc),
            )
            return result, None

    def _run_transform(
        self,
        *,
        df: pd.DataFrame,
        dataset: Dataset,
        steps: list[dict[str, Any]],
        correlation_id: str,
        session_id: str,
        actor: str,
        logger: PipelineLogger,
        tracer: PipelineTracer,
        metrics: MetricsCollector,
    ) -> tuple[StageResult, pd.DataFrame, TransformationRun | None]:
        stage_start = utc_now()
        metrics.start_stage(PipelineStage.TRANSFORM.value)
        logger.info("Starting transformation stage", steps=len(steps))
        try:
            with tracer.span("transform", steps=len(steps)):
                from src.transformation.engine import TransformationEngine
                engine = TransformationEngine(config=self.config, db=self.db, logger=logger)
                transformed_df, run = engine.transform(
                    df=df,
                    dataset=dataset,
                    steps=steps,
                    correlation_id=correlation_id,
                )
            metrics.end_stage()
            result = StageResult(
                stage=PipelineStage.TRANSFORM,
                status=PipelineStatus.SUCCESS,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                artifacts={"steps_completed": len(run.steps), "output_path": run.output_path},
            )
            return result, transformed_df, run
        except Exception as exc:
            logger.error("Transformation stage failed", error=str(exc))
            metrics.end_stage(error=str(exc))
            result = StageResult(
                stage=PipelineStage.TRANSFORM,
                status=PipelineStatus.FAILED,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                error_message=str(exc),
            )
            return result, df, None

    def _run_anomaly(
        self,
        *,
        df: pd.DataFrame,
        dataset: Dataset,
        correlation_id: str,
        session_id: str,
        actor: str,
        logger: PipelineLogger,
        tracer: PipelineTracer,
        metrics: MetricsCollector,
    ) -> tuple[StageResult, AnomalyReport | None]:
        stage_start = utc_now()
        metrics.start_stage(PipelineStage.ANOMALY_DETECT.value)
        logger.info("Starting anomaly detection stage")
        try:
            with tracer.span("anomaly_detect"):
                from src.anomaly.engine import AnomalyEngine
                engine = AnomalyEngine(config=self.config, db=self.db, logger=logger)
                anomaly_report = engine.detect(df=df, dataset=dataset, correlation_id=correlation_id)
            for _ in anomaly_report.findings:
                metrics.record_anomaly()
            metrics.end_stage()
            result = StageResult(
                stage=PipelineStage.ANOMALY_DETECT,
                status=PipelineStatus.SUCCESS,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                artifacts={
                    "findings": anomaly_report.total_findings,
                    "critical": anomaly_report.critical_count,
                },
            )
            return result, anomaly_report
        except Exception as exc:
            logger.error("Anomaly detection stage failed", error=str(exc))
            metrics.end_stage(error=str(exc))
            result = StageResult(
                stage=PipelineStage.ANOMALY_DETECT,
                status=PipelineStatus.FAILED,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                error_message=str(exc),
            )
            return result, None

    def _run_governance(
        self,
        *,
        dataset: Dataset,
        owner: str,
        steward: str,
        domain: str,
        classification: str,
        correlation_id: str,
        session_id: str,
        actor: str,
        logger: PipelineLogger,
        tracer: PipelineTracer,
        metrics: MetricsCollector,
    ) -> tuple[StageResult, GovernanceRecord | None]:
        stage_start = utc_now()
        metrics.start_stage(PipelineStage.GOVERNANCE.value)
        logger.info("Starting governance stage", owner=owner, steward=steward)
        try:
            with tracer.span("governance"):
                from src.governance.engine import GovernanceEngine
                engine = GovernanceEngine(config=self.config, db=self.db, logger=logger)
                gov_record = engine.run(
                    dataset=dataset,
                    correlation_id=correlation_id,
                    owner=owner,
                    steward=steward,
                    domain=domain,
                    classification=classification,
                )
            metrics.end_stage()
            result = StageResult(
                stage=PipelineStage.GOVERNANCE,
                status=PipelineStatus.SUCCESS,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                artifacts={"governance_id": gov_record.governance_id},
            )
            return result, gov_record
        except Exception as exc:
            logger.error("Governance stage failed", error=str(exc))
            metrics.end_stage(error=str(exc))
            result = StageResult(
                stage=PipelineStage.GOVERNANCE,
                status=PipelineStatus.FAILED,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                error_message=str(exc),
            )
            return result, None

    def _run_lineage(
        self,
        *,
        dataset: Dataset,
        stages_completed: list[str],
        correlation_id: str,
        session_id: str,
        actor: str,
        logger: PipelineLogger,
        tracer: PipelineTracer,
        metrics: MetricsCollector,
    ) -> tuple[StageResult, list[LineageRecord]]:
        stage_start = utc_now()
        metrics.start_stage(PipelineStage.LINEAGE.value)
        logger.info("Starting lineage tracking stage")
        try:
            with tracer.span("lineage"):
                from src.lineage.engine import LineageEngine
                engine = LineageEngine(config=self.config, db=self.db, logger=logger)
                lineage_records = engine.record_pipeline_lineage(
                    dataset=dataset,
                    stages_completed=stages_completed,
                    correlation_id=correlation_id,
                )
            metrics.end_stage()
            result = StageResult(
                stage=PipelineStage.LINEAGE,
                status=PipelineStatus.SUCCESS,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                artifacts={"lineage_records": len(lineage_records)},
            )
            return result, lineage_records
        except Exception as exc:
            logger.error("Lineage stage failed", error=str(exc))
            metrics.end_stage(error=str(exc))
            result = StageResult(
                stage=PipelineStage.LINEAGE,
                status=PipelineStatus.FAILED,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                error_message=str(exc),
            )
            return result, []

    def _run_reporting(
        self,
        *,
        dataset: Dataset,
        val_report: ValidationReport | None,
        gov_record: GovernanceRecord | None,
        audit_events: list[Any],
        lineage_records: list[LineageRecord],
        report_types: list[str],
        report_formats: list[str],
        correlation_id: str,
        session_id: str,
        actor: str,
        logger: PipelineLogger,
        tracer: PipelineTracer,
        metrics: MetricsCollector,
    ) -> tuple[StageResult, dict[str, str]]:
        stage_start = utc_now()
        metrics.start_stage(PipelineStage.REPORT.value)
        logger.info("Starting reporting stage", types=report_types, formats=report_formats)
        report_paths: dict[str, str] = {}
        try:
            with tracer.span("report"):
                from src.lineage.engine import LineageEngine
                from src.reporting.engine import ReportingEngine

                lineage_engine = LineageEngine(config=self.config, db=self.db, logger=logger)
                lineage_graph = lineage_engine.get_lineage_graph(dataset.dataset_id)

                reporting_engine = ReportingEngine(config=self.config, db=self.db, logger=logger)

                for rtype_str in report_types:
                    try:
                        rtype = ReportType(rtype_str)
                    except ValueError:
                        logger.warning("Unknown report type, skipping", type=rtype_str)
                        continue
                    for fmt_str in report_formats:
                        try:
                            fmt = ReportFormat(fmt_str)
                        except ValueError:
                            logger.warning("Unknown format, skipping", format=fmt_str)
                            continue
                        meta = reporting_engine.generate(
                            report_type=rtype,
                            format=fmt,
                            dataset=dataset,
                            validation_report=val_report,
                            gov_record=gov_record,
                            audit_events=audit_events,
                            lineage_graph=lineage_graph,
                            lineage_records=lineage_records,
                            correlation_id=correlation_id,
                        )
                        key = f"{rtype_str}_{fmt_str}"
                        report_paths[key] = meta.content_path

            metrics.end_stage()
            result = StageResult(
                stage=PipelineStage.REPORT,
                status=PipelineStatus.SUCCESS,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                artifacts={"reports_generated": len(report_paths)},
            )
            return result, report_paths
        except Exception as exc:
            import traceback
            traceback.print_exc()
            logger.error("Reporting stage failed", error=str(exc))
            metrics.end_stage(error=str(exc))
            result = StageResult(
                stage=PipelineStage.REPORT,
                status=PipelineStatus.FAILED,
                started_at=stage_start,
                completed_at=utc_now(),
                duration_ms=duration_ms(stage_start),
                error_message=str(exc),
            )
            return result, {}

    # ------------------------------------------------------------------ #
    # Helpers                                                             #
    # ------------------------------------------------------------------ #

    def _record_audit(
        self,
        command: str,
        outcome: str,
        duration_ms: float,
        correlation_id: str,
        session_id: str,
        stage: str,
        actor: str,
        **kwargs: Any,
    ) -> None:
        """Convenience wrapper to persist an audit event."""
        try:
            from src.audit.engine import AuditEngine
            audit_engine = AuditEngine(config=self.config, db=self.db, logger=self._logger)
            audit_engine.record(
                command=command,
                outcome=outcome,
                duration_ms=duration_ms,
                correlation_id=correlation_id,
                session_id=session_id,
                stage=stage,
                actor=actor,
                **kwargs,
            )
        except Exception:
            pass  # Audit failures are non-fatal

    def _fail_early(
        self,
        *,
        run_id: str,
        dataset_name: str,
        correlation_id: str,
        started_at: datetime,
        stages: list[StageResult],
        metrics: MetricsCollector,
        reason: str,
    ) -> tuple[PipelineResult, ExecutionSummary]:
        """Build a failed PipelineResult when a critical early stage fails."""
        metrics.set_status("failed")
        completed_at = utc_now()
        total_ms = duration_ms(started_at, completed_at)
        result = PipelineResult(
            run_id=run_id,
            dataset_id="",
            dataset_name=dataset_name,
            status=PipelineStatus.FAILED,
            stages=stages,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=total_ms,
            correlation_id=correlation_id,
            summary=f"Pipeline failed: {reason}",
        )
        return result, metrics.summarise()

    def _build_summary(
        self,
        stages: list[StageResult],
        quality: QualityScore,
        anomaly_report: AnomalyReport | None,
    ) -> str:
        """Build a one-line human-readable summary string."""
        parts = [
            f"Quality: {quality.overall*100:.0f}%",
            f"Stages: {sum(1 for s in stages if s.status==PipelineStatus.SUCCESS)}/{len(stages)} passed",
        ]
        if anomaly_report:
            parts.append(f"Anomalies: {anomaly_report.total_findings}")
        return " | ".join(parts)

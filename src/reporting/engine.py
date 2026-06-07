"""
DataPipeline CLI — Reporting Engine

Generates reports in multiple formats using the data from Validation, Governance,
Lineage, and Audit layers.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.common.config import AppConfig
from src.common.models import (
    Dataset,
    GovernanceRecord,
    LineageRecord,
    ReportFormat,
    ReportMetadata,
    ReportType,
    ValidationReport,
)
from src.common.utils import ensure_dir, file_size_bytes, generate_id, get_actor, utc_now
from src.observability.logger import PipelineLogger
from src.persistence.database import DatabaseManager
from src.persistence.repositories import ReportRepository

from src.reporting.generators.quality_report import QualityReportGenerator
from src.reporting.generators.governance_report import GovernanceReportGenerator
from src.reporting.generators.audit_report import AuditReportGenerator
from src.reporting.generators.lineage_report import LineageReportGenerator

from src.reporting.formatters.json_formatter import JsonFormatter
from src.reporting.formatters.markdown_formatter import MarkdownFormatter
from src.reporting.formatters.html_formatter import HtmlFormatter
from src.reporting.formatters.csv_formatter import CsvFormatter


class ReportingEngine:
    """Engine for generating and persisting pipeline reports."""

    def __init__(self, config: AppConfig, db: DatabaseManager, logger: PipelineLogger) -> None:
        self.config = config
        self.db = db
        self.logger = logger
        self._report_repo = ReportRepository(db)

    def generate(
        self,
        *,
        report_type: ReportType,
        format: ReportFormat,
        dataset: Dataset,
        validation_report: ValidationReport | None = None,
        gov_record: GovernanceRecord | None = None,
        audit_events: list[Any] | None = None,
        lineage_graph: Any | None = None,
        lineage_records: list[LineageRecord] | None = None,
        correlation_id: str = "",
    ) -> ReportMetadata:
        """Generate a report of the given type and format."""
        
        self.logger.debug(f"Generating {report_type.value} report in {format.value} format")
        
        # 1. Generate Raw Data
        data: dict[str, Any] = {}
        
        from src.persistence.repositories import (
            ValidationRepository,
            DatasetRepository,
            GovernanceRepository,
        )
        
        if report_type == ReportType.QUALITY:
            if not validation_report:
                val_repo = ValidationRepository(self.db)
                validation_report = val_repo.find_latest_by_dataset(dataset.dataset_id)
            if validation_report:
                gen = QualityReportGenerator(val_repo=ValidationRepository(self.db), dataset_repo=DatasetRepository(self.db))
                data = gen.generate(dataset, validation_report)
                
        elif report_type == ReportType.GOVERNANCE:
            if not gov_record:
                gov_repo = GovernanceRepository(self.db)
                gov_record = gov_repo.find_by_dataset(dataset.dataset_id)
            if gov_record:
                from src.governance.stewardship import StewardshipService
                svc = StewardshipService(gov_repo=GovernanceRepository(self.db), logger=self.logger)
                compliance = svc.compliance_check(gov_record)
                gen2 = GovernanceReportGenerator()
                data = gen2.generate(dataset, gov_record, compliance)
                
        elif report_type == ReportType.AUDIT:
            if audit_events is None:
                audit_events = []
            gen3 = AuditReportGenerator()
            data = gen3.generate(audit_events, correlation_id)
            
        elif report_type == ReportType.LINEAGE:
            if lineage_graph is None or lineage_records is None:
                from src.lineage.engine import LineageEngine
                lin_eng = LineageEngine(config=self.config, db=self.db, logger=self.logger)
                lineage_graph = lin_eng.get_lineage_graph(dataset.dataset_id)
                lineage_records = lin_eng.tracker.get_lineage_chain(dataset.dataset_id)
            gen4 = LineageReportGenerator()
            data = gen4.generate(dataset, lineage_graph, lineage_records)
            
        # 2. Format output
        output_str = ""
        if format == ReportFormat.JSON:
            output_str = JsonFormatter().format(data, report_type.value)
            ext = ".json"
        elif format == ReportFormat.MARKDOWN:
            output_str = MarkdownFormatter().format(data, report_type.value)
            ext = ".md"
        elif format == ReportFormat.HTML:
            output_str = HtmlFormatter().format(data, report_type.value)
            ext = ".html"
        elif format == ReportFormat.CSV:
            output_str = CsvFormatter().format(data, report_type.value)
            ext = ".csv"

        # 3. Save to disk
        out_dir = Path(self.config.output.directory) / dataset.name
        ensure_dir(out_dir)
        ts = utc_now().strftime("%Y%m%d_%H%M%S")
        filename = f"{report_type.value}_{ts}{ext}"
        filepath = out_dir / filename
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(output_str)
            
        # 4. Save metadata
        meta = ReportMetadata(
            dataset_id=dataset.dataset_id,
            report_type=report_type,
            format=format,
            content_path=str(filepath),
            generated_by=get_actor(),
            size_bytes=file_size_bytes(filepath),
            correlation_id=correlation_id,
        )
        self._report_repo.save(meta)
        
        # 5. Audit log
        from src.audit.engine import AuditEngine
        AuditEngine(config=self.config, db=self.db, logger=self.logger).record(
            command="generate-report",
            outcome="success",
            duration_ms=0.0, # Approximate
            correlation_id=correlation_id,
            stage="report",
            actor=get_actor(),
            report_type=report_type.value,
            format=format.value,
            path=str(filepath),
        )
        
        return meta

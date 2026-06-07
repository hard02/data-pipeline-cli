import pytest
import os
from pathlib import Path

from src.reporting.engine import ReportingEngine
from src.common.models import ReportType, ReportFormat, ReportMetadata

def test_reporting_engine_generate_json(db_manager, mock_logger, mock_config, mock_dataset):
    engine = ReportingEngine(
        config=mock_config,
        db=db_manager,
        logger=mock_logger
    )

    meta = engine.generate(
        report_type=ReportType.QUALITY,
        format=ReportFormat.JSON,
        dataset=mock_dataset,
        correlation_id="test-corr-id"
    )

    assert isinstance(meta, ReportMetadata)
    assert meta.report_type == ReportType.QUALITY
    assert meta.format == ReportFormat.JSON
    assert Path(meta.content_path).exists()
    assert meta.size_bytes > 0
    assert meta.content_path.endswith(".json")

def test_reporting_engine_generate_markdown(db_manager, mock_logger, mock_config, mock_dataset):
    engine = ReportingEngine(
        config=mock_config,
        db=db_manager,
        logger=mock_logger
    )

    meta = engine.generate(
        report_type=ReportType.QUALITY,
        format=ReportFormat.MARKDOWN,
        dataset=mock_dataset,
        correlation_id="test-corr-id"
    )

    assert isinstance(meta, ReportMetadata)
    assert meta.report_type == ReportType.QUALITY
    assert meta.format == ReportFormat.MARKDOWN
    assert Path(meta.content_path).exists()
    assert meta.size_bytes > 0
    assert meta.content_path.endswith(".md")

def test_reporting_engine_generate_html(db_manager, mock_logger, mock_config, mock_dataset):
    engine = ReportingEngine(
        config=mock_config,
        db=db_manager,
        logger=mock_logger
    )

    meta = engine.generate(
        report_type=ReportType.QUALITY,
        format=ReportFormat.HTML,
        dataset=mock_dataset,
        correlation_id="test-corr-id"
    )

    assert isinstance(meta, ReportMetadata)
    assert meta.report_type == ReportType.QUALITY
    assert meta.format == ReportFormat.HTML
    assert Path(meta.content_path).exists()
    assert meta.size_bytes > 0
    assert meta.content_path.endswith(".html")

import pytest
from unittest.mock import patch, MagicMock
from src.pipeline.orchestrator import PipelineOrchestrator
from src.common.models import *
import pandas as pd
import uuid

@patch("src.ingestion.ingestor.DataIngestor")
@patch("src.validation.engine.ValidationEngine")
@patch("src.transformation.engine.TransformationEngine")
@patch("src.anomaly.engine.AnomalyEngine")
@patch("src.governance.engine.GovernanceEngine")
@patch("src.lineage.engine.LineageEngine")
@patch("src.reporting.engine.ReportingEngine")
def test_pipeline_orchestrator_run_success(
    mock_reporting, mock_lineage, mock_gov, mock_anomaly,
    mock_transform, mock_validate, mock_ingest,
    db_manager, mock_config, mock_logger, mock_dataset, sample_dataframe
):
    # Setup mocks
    mock_ingest_inst = mock_ingest.return_value
    mock_ingest_inst.ingest.return_value = (mock_dataset, sample_dataframe)
    
    mock_validate_inst = mock_validate.return_value
    mock_val_report = MagicMock()
    mock_val_report.passed = True
    mock_val_report.rules_failed = 0
    mock_val_report.quality_score = QualityScore(overall=1.0)
    mock_validate_inst.validate.return_value = mock_val_report
    
    mock_transform_inst = mock_transform.return_value
    mock_transform_run = MagicMock()
    mock_transform_run.status = TransformStatus.SUCCESS
    mock_transform_run.steps = []
    mock_transform_run.output_path = "out.csv"
    mock_transform_inst.transform.return_value = (sample_dataframe, mock_transform_run)
    
    mock_anomaly_inst = mock_anomaly.return_value
    mock_anomaly_report = MagicMock()
    mock_anomaly_report.critical_count = 0
    mock_anomaly_report.error_count = 0
    mock_anomaly_report.total_findings = 0
    mock_anomaly_inst.detect.return_value = mock_anomaly_report
    
    mock_gov_inst = mock_gov.return_value
    mock_gov_record = MagicMock()
    mock_gov_record.governance_id = "123"
    mock_gov_inst.run.return_value = mock_gov_record
    
    mock_lineage_inst = mock_lineage.return_value
    mock_lineage_inst.record_pipeline_lineage.return_value = []
    
    mock_reporting_inst = mock_reporting.return_value
    mock_reporting_meta = MagicMock()
    mock_reporting_meta.content_path = "path/to/report"
    mock_reporting_inst.generate.return_value = mock_reporting_meta

    orchestrator = PipelineOrchestrator(config=mock_config, db=db_manager, logger=mock_logger)
    
    # No need to set enabled flags, orchestrator uses skip_steps
    mock_config.transformation.steps = [{"transform": "drop_columns", "params": {}}]
    
    correlation_id = str(uuid.uuid4())
    
    result, final_df = orchestrator.run(
        file_path="test.csv",
        schema_path=None,
        owner="test_owner",
        correlation_id=correlation_id
    )
    
    assert result.status == PipelineStatus.SUCCESS
    mock_ingest_inst.ingest.assert_called_once()
    mock_validate_inst.validate.assert_called_once()
    mock_transform_inst.transform.assert_called_once()
    mock_anomaly_inst.detect.assert_called_once()
    mock_gov_inst.run.assert_called_once()

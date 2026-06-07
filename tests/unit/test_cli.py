import pytest
from unittest.mock import patch, MagicMock
from click.testing import CliRunner
import sys
import uuid

from src.cli.main import cli, main
from src.cli.display import (
    print_banner, print_success, print_error, print_warning,
    print_dataset_info, print_validation_report,
    print_anomaly_report, print_governance_record, print_lineage_graph,
    print_pipeline_result
)
from src.common.exceptions import DataPipelineError
from src.common.models import *
from src.common.utils import utc_now

@pytest.fixture
def runner():
    return CliRunner()

def dummy_dataset():
    return Dataset(
        dataset_id=str(uuid.uuid4()),
        name="test",
        source_path="test.csv",
        version="1.0",
        row_count=10,
        column_count=2,
        file_size_bytes=100,
        file_hash="hash",
        columns=["a", "b"],
        ingested_at=utc_now(),
        ingested_by="user",
        correlation_id="corr"
    )

def dummy_validation_report():
    return ValidationReport(
        dataset_id=str(uuid.uuid4()),
        schema_name="schema",
        passed=True,
        total_rules=1,
        rules_passed=1,
        rules_failed=0,
        rule_results=[],
        quality_score=QualityScore(overall_score=100.0, completeness=100.0, consistency=100.0, accuracy=100.0, timeliness=100.0, validity=100.0, uniqueness=100.0),
        executed_at=utc_now(),
        duration_ms=10.0,
        correlation_id="corr"
    )

def dummy_transformation_run():
    return TransformationRun(
        dataset_id=str(uuid.uuid4()),
        input_hash="hash_in",
        output_hash="hash_out",
        steps=[],
        status=TransformStatus.SUCCESS,
        started_at=utc_now(),
        completed_at=utc_now(),
        duration_ms=10.0,
        correlation_id="corr",
        output_path="/out"
    )

def dummy_anomaly_report():
    return AnomalyReport(
        dataset_id=str(uuid.uuid4()),
        findings=[],
        detected_at=utc_now(),
        duration_ms=10.0,
        correlation_id="corr"
    )

def dummy_governance_record():
    return GovernanceRecord(
        dataset_id=str(uuid.uuid4()),
        owner="owner",
        steward="steward",
        domain="domain",
        classification=DataClassification.PUBLIC,
        lifecycle_state=LifecycleState.ACTIVE,
        tags=[],
        compliance_notes="",
        created_at=utc_now(),
        updated_at=utc_now(),
        correlation_id="corr"
    )

def dummy_pipeline_result():
    return PipelineResult(
        dataset_id=str(uuid.uuid4()),
        dataset_name="test",
        status=PipelineStatus.SUCCESS,
        started_at=utc_now(),
        completed_at=utc_now(),
        duration_ms=10.0,
        correlation_id="corr",
        stages=[]
    )


# Test main.py
def test_main_success(runner):
    with patch("src.cli.main.cli") as mock_cli:
        mock_cli.return_value = None
        main()

def test_main_datapipeline_error(runner):
    with patch("src.cli.main.cli") as mock_cli:
        err = DataPipelineError("Test error", remediation="Fix it")
        err.exit_code = 42
        mock_cli.side_effect = err
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 42

def test_main_click_exception(runner):
    with patch("src.cli.main.cli") as mock_cli:
        import click
        mock_cli.side_effect = click.ClickException("Click err")
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code != 0

def test_main_abort(runner):
    with patch("src.cli.main.cli") as mock_cli:
        import click
        mock_cli.side_effect = click.exceptions.Abort()
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 130

def test_main_keyboard_interrupt(runner):
    with patch("src.cli.main.cli") as mock_cli:
        mock_cli.side_effect = KeyboardInterrupt()
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 130

def test_cli_help(runner):
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "DataPipeline CLI" in result.output

@patch("src.cli.commands.ingest.load_config")
@patch("src.cli.commands.ingest.get_database")
@patch("src.ingestion.ingestor.DataIngestor")
@patch("src.governance.engine.GovernanceEngine")
def test_ingest_command(mock_gov_engine, mock_ingestor, mock_db, mock_load, runner):
    mock_ingestor_instance = mock_ingestor.return_value
    mock_dataset = dummy_dataset()
    mock_ingestor_instance.ingest.return_value = (mock_dataset, MagicMock())

    result = runner.invoke(cli, ["ingest", "test.csv", "--owner", "alice"])
    assert result.exit_code == 0
    assert "Dataset ingested successfully" in result.output
    mock_gov_engine.return_value.run.assert_called_once()

@patch("src.cli.commands.ingest.load_config")
def test_ingest_command_error(mock_load, runner):
    mock_load.side_effect = DataPipelineError("Config error")
    result = runner.invoke(cli, ["ingest", "test.csv"])
    assert result.exit_code == 1

@patch("src.cli.commands.ingest.load_config")
def test_ingest_command_exception(mock_load, runner):
    mock_load.side_effect = Exception("Unknown error")
    result = runner.invoke(cli, ["ingest", "test.csv"])
    assert result.exit_code == 1

@patch("src.cli.commands.validate.load_config")
@patch("src.cli.commands.validate.get_database")
@patch("src.ingestion.ingestor.DataIngestor")
@patch("src.validation.engine.ValidationEngine")
def test_validate_command(mock_engine, mock_ingestor, mock_db, mock_load, runner):
    mock_ingestor_instance = mock_ingestor.return_value
    mock_ingestor_instance.ingest.return_value = (dummy_dataset(), MagicMock())
    
    mock_engine_instance = mock_engine.return_value
    mock_report = dummy_validation_report()
    mock_engine_instance.validate.return_value = mock_report

    result = runner.invoke(cli, ["validate", "test.csv"])
    assert result.exit_code == 0
    mock_engine_instance.validate.assert_called_once()

@patch("src.cli.commands.validate.load_config")
@patch("src.cli.commands.validate.get_database")
@patch("src.ingestion.ingestor.DataIngestor")
@patch("src.validation.engine.ValidationEngine")
def test_validate_command_fail(mock_engine, mock_ingestor, mock_db, mock_load, runner):
    mock_ingestor_instance = mock_ingestor.return_value
    mock_ingestor_instance.ingest.return_value = (dummy_dataset(), MagicMock())

    mock_engine_instance = mock_engine.return_value
    mock_report = dummy_validation_report()
    mock_report.passed = False
    mock_engine_instance.validate.return_value = mock_report

    result = runner.invoke(cli, ["validate", "test.csv", "--strict"])
    assert result.exit_code == 6

@patch("src.cli.commands.validate.load_config")
def test_validate_command_error(mock_load, runner):
    mock_load.side_effect = DataPipelineError("err")
    result = runner.invoke(cli, ["validate", "test.csv"])
    assert result.exit_code != 0

@patch("src.cli.commands.validate.load_config")
def test_validate_command_exception(mock_load, runner):
    mock_load.side_effect = Exception("err")
    result = runner.invoke(cli, ["validate", "test.csv"])
    assert result.exit_code != 0

@patch("src.cli.commands.transform.load_config")
@patch("src.cli.commands.transform.get_database")
@patch("src.ingestion.ingestor.DataIngestor")
@patch("src.transformation.engine.TransformationEngine")
def test_transform_command(mock_engine, mock_ingestor, mock_db, mock_load, runner):
    mock_load_val = MagicMock()
    mock_load_val.transformation.steps = [{"name": "test"}]
    mock_load.return_value = mock_load_val

    mock_ingestor_instance = mock_ingestor.return_value
    mock_ingestor_instance.ingest.return_value = (dummy_dataset(), MagicMock())

    mock_engine_instance = mock_engine.return_value
    mock_run = dummy_transformation_run()
    mock_engine_instance.transform.return_value = (MagicMock(), mock_run)

    result = runner.invoke(cli, ["transform", "test.csv"])
    assert result.exit_code == 0
    mock_engine_instance.transform.assert_called_once()

@patch("src.cli.commands.transform.load_config")
def test_transform_command_error(mock_load, runner):
    mock_load.side_effect = DataPipelineError("err")
    result = runner.invoke(cli, ["transform", "test.csv"])
    assert result.exit_code != 0

@patch("src.cli.commands.transform.load_config")
def test_transform_command_exception(mock_load, runner):
    mock_load.side_effect = Exception("err")
    result = runner.invoke(cli, ["transform", "test.csv"])
    assert result.exit_code != 0

@patch("src.cli.commands.anomaly_detect.load_config")
@patch("src.cli.commands.anomaly_detect.get_database")
@patch("src.ingestion.ingestor.DataIngestor")
@patch("src.anomaly.engine.AnomalyEngine")
def test_anomaly_detect_command(mock_engine, mock_ingestor, mock_db, mock_load, runner):
    mock_ingestor_instance = mock_ingestor.return_value
    mock_ingestor_instance.ingest.return_value = (dummy_dataset(), MagicMock())

    mock_engine_instance = mock_engine.return_value
    mock_report = dummy_anomaly_report()
    mock_engine_instance.detect.return_value = mock_report

    result = runner.invoke(cli, ["anomaly-detect", "test.csv"])
    assert result.exit_code == 0
    mock_engine_instance.detect.assert_called_once()

@patch("src.cli.commands.anomaly_detect.load_config")
def test_anomaly_detect_command_error(mock_load, runner):
    mock_load.side_effect = DataPipelineError("err")
    result = runner.invoke(cli, ["anomaly-detect", "test.csv"])
    assert result.exit_code != 0

@patch("src.cli.commands.anomaly_detect.load_config")
def test_anomaly_detect_command_exception(mock_load, runner):
    mock_load.side_effect = Exception("err")
    result = runner.invoke(cli, ["anomaly-detect", "test.csv"])
    assert result.exit_code != 0

@patch("src.cli.commands.governance.load_config")
@patch("src.cli.commands.governance.get_database")
@patch("src.ingestion.ingestor.DataIngestor")
@patch("src.governance.engine.GovernanceEngine")
def test_governance_command(mock_engine, mock_ingestor, mock_db, mock_load, runner):
    mock_ingestor_instance = mock_ingestor.return_value
    mock_dataset = dummy_dataset()
    mock_ingestor_instance.ingest.return_value = (mock_dataset, MagicMock())

    mock_engine_instance = mock_engine.return_value
    mock_record = dummy_governance_record()
    mock_engine_instance.run.return_value = mock_record

    uid = str(uuid.uuid4())
    result = runner.invoke(cli, ["governance", uid, "--owner", "alice"])
    assert result.exit_code == 0
    mock_engine_instance.run.assert_called_once()

@patch("src.cli.commands.governance.load_config")
def test_governance_command_error(mock_load, runner):
    mock_load.side_effect = DataPipelineError("err")
    result = runner.invoke(cli, ["governance", str(uuid.uuid4())])
    assert result.exit_code != 0

@patch("src.cli.commands.governance.load_config")
def test_governance_command_exception(mock_load, runner):
    mock_load.side_effect = Exception("err")
    result = runner.invoke(cli, ["governance", str(uuid.uuid4())])
    assert result.exit_code != 0

@patch("src.cli.commands.lineage.load_config")
@patch("src.cli.commands.lineage.get_database")
@patch("src.lineage.engine.LineageEngine")
@patch("src.persistence.repositories.DatasetRepository")
def test_lineage_command(mock_repo, mock_engine, mock_db, mock_load, runner):
    mock_engine_instance = mock_engine.return_value
    mock_graph = MagicMock()
    mock_graph.get_nodes.return_value = {}
    mock_graph.get_edges.return_value = []
    mock_graph.get_depth.return_value = 0
    mock_graph.to_mermaid.return_value = ""
    mock_engine_instance.get_lineage_graph.return_value = mock_graph
    
    mock_repo_instance = mock_repo.return_value
    ds = dummy_dataset()
    mock_repo_instance.get.return_value = ds

    uid = ds.dataset_id
    result = runner.invoke(cli, ["lineage", uid])
    assert result.exit_code == 0
    mock_engine_instance.get_lineage_graph.assert_called_once_with(uid)

@patch("src.cli.commands.lineage.load_config")
def test_lineage_command_error(mock_load, runner):
    mock_load.side_effect = DataPipelineError("err")
    result = runner.invoke(cli, ["lineage", str(uuid.uuid4())])
    assert result.exit_code != 0

@patch("src.cli.commands.lineage.load_config")
def test_lineage_command_exception(mock_load, runner):
    mock_load.side_effect = Exception("err")
    result = runner.invoke(cli, ["lineage", str(uuid.uuid4())])
    assert result.exit_code != 0

@patch("src.cli.commands.audit.load_config")
@patch("src.cli.commands.audit.get_database")
@patch("src.persistence.repositories.AuditRepository")
def test_audit_command(mock_repo, mock_db, mock_load, runner):
    mock_repo_instance = mock_repo.return_value
    mock_repo_instance.query.return_value = []
    mock_repo_instance.count.return_value = 0

    result = runner.invoke(cli, ["audit", "--command", "ingest", "--limit", "10"])
    assert result.exit_code == 0
    mock_repo_instance.query.assert_called_once()

@patch("src.cli.commands.audit.load_config")
def test_audit_command_error(mock_load, runner):
    mock_load.side_effect = DataPipelineError("err")
    result = runner.invoke(cli, ["audit"])
    assert result.exit_code != 0

@patch("src.cli.commands.audit.load_config")
def test_audit_command_exception(mock_load, runner):
    mock_load.side_effect = Exception("err")
    result = runner.invoke(cli, ["audit"])
    assert result.exit_code != 0

@patch("src.cli.commands.report.load_config")
@patch("src.cli.commands.report.get_database")
@patch("src.ingestion.ingestor.DataIngestor")
@patch("src.validation.engine.ValidationEngine")
@patch("src.lineage.engine.LineageEngine")
@patch("src.governance.engine.GovernanceEngine")
@patch("src.persistence.repositories.DatasetRepository")
@patch("src.persistence.repositories.AuditRepository")
@patch("src.persistence.repositories.GovernanceRepository")
@patch("src.reporting.engine.ReportingEngine")
def test_report_command(mock_reporting_engine, mock_gov_repo, mock_audit_repo, mock_repo, mock_gov, mock_lin, mock_val, mock_ingestor, mock_db, mock_load, runner):
    mock_engine_instance = mock_reporting_engine.return_value
    mock_engine_instance.generate.return_value = MagicMock()
    
    mock_ingestor_instance = mock_ingestor.return_value
    mock_ingestor_instance.ingest.return_value = (dummy_dataset(), MagicMock())
    
    mock_repo_instance = mock_repo.return_value
    ds = dummy_dataset()
    mock_repo_instance.get.return_value = ds

    uid = ds.dataset_id
    result = runner.invoke(cli, ["report", uid])
    assert result.exit_code == 0
    mock_engine_instance.generate.assert_called_once()

@patch("src.cli.commands.report.load_config")
def test_report_command_error(mock_load, runner):
    mock_load.side_effect = DataPipelineError("err")
    result = runner.invoke(cli, ["report", str(uuid.uuid4())])
    assert result.exit_code != 0

@patch("src.cli.commands.report.load_config")
def test_report_command_exception(mock_load, runner):
    mock_load.side_effect = Exception("err")
    result = runner.invoke(cli, ["report", str(uuid.uuid4())])
    assert result.exit_code != 0

@patch("src.cli.commands.pipeline_run.load_config")
@patch("src.cli.commands.pipeline_run.get_database")
@patch("src.pipeline.orchestrator.PipelineOrchestrator")
def test_pipeline_run_command(mock_orch, mock_db, mock_load, runner):
    mock_orch_instance = mock_orch.return_value
    mock_result = dummy_pipeline_result()
    mock_orch_instance.run.return_value = (mock_result, MagicMock())

    result = runner.invoke(cli, ["pipeline-run", "test.csv"])
    assert result.exit_code == 0
    mock_orch_instance.run.assert_called_once()

@patch("src.cli.commands.pipeline_run.load_config")
@patch("src.cli.commands.pipeline_run.get_database")
@patch("src.pipeline.orchestrator.PipelineOrchestrator")
def test_pipeline_run_command_fail(mock_orch, mock_db, mock_load, runner):
    mock_orch_instance = mock_orch.return_value
    mock_result = dummy_pipeline_result()
    mock_result.status = PipelineStatus.FAILED
    mock_orch_instance.run.return_value = (mock_result, MagicMock())

    result = runner.invoke(cli, ["pipeline-run", "test.csv"])
    assert result.exit_code == 1

@patch("src.cli.commands.pipeline_run.load_config")
def test_pipeline_run_command_error(mock_load, runner):
    mock_load.side_effect = DataPipelineError("err")
    result = runner.invoke(cli, ["pipeline-run", "test.csv"])
    assert result.exit_code != 0

@patch("src.cli.commands.pipeline_run.load_config")
def test_pipeline_run_command_exception(mock_load, runner):
    mock_load.side_effect = Exception("err")
    result = runner.invoke(cli, ["pipeline-run", "test.csv"])
    assert result.exit_code != 0

def test_cli_display_funcs():
    from src.cli.display import print_info, print_error, print_warning, print_success, print_json
    print_info("testing info")
    print_error("testing error")
    print_warning("testing warning")
    print_success("testing success")
    print_json({"test": "json"})


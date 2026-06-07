import pytest
from pathlib import Path

from src.pipeline.orchestrator import PipelineOrchestrator
from src.common.models import PipelineStatus

def test_pipeline_orchestrator_success(db_manager, mock_logger, mock_config, temp_dir):
    # Create a simple CSV file
    csv_file = temp_dir / "test_orchestrator.csv"
    csv_file.write_text("id,name,value\n1,alice,100\n2,bob,200\n")

    # Set some sensible config defaults to ensure minimal pipeline run succeeds
    mock_config.governance.owner = "test-owner"
    mock_config.output.directory = str(temp_dir / "reports")
    mock_config.output.report_types = ["quality"]
    mock_config.output.formats = ["json"]
    mock_config.transformation.steps = []  # No transformations

    orch = PipelineOrchestrator(
        config=mock_config,
        db=db_manager,
        logger=mock_logger
    )

    result, summary = orch.run(
        file_path=str(csv_file),
        owner="test-owner",
    )

    # Pipeline should succeed
    assert result.status == PipelineStatus.SUCCESS
    assert result.dataset_name == "test_orchestrator"
    
    # We expect all stages to be completed
    assert len(result.stages) > 0

    # Ensure stages don't contain any FAILED status
    for stage in result.stages:
        assert stage.status == PipelineStatus.SUCCESS

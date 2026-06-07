import pytest
from click.testing import CliRunner
from unittest.mock import patch, MagicMock
from src.cli.main import cli
import uuid
from src.common.models import *
from src.common.utils import utc_now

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

@patch("src.cli.commands.pipeline_run.load_config")
@patch("src.cli.commands.pipeline_run.get_database")
@patch("src.pipeline.orchestrator.PipelineOrchestrator")
def test_pipeline_run_command(mock_orch, mock_db, mock_load):
    runner = CliRunner()
    mock_orch_instance = mock_orch.return_value
    mock_result = dummy_pipeline_result()
    mock_orch_instance.run_pipeline.return_value = (mock_result, MagicMock())

    result = runner.invoke(cli, ["pipeline-run", "test.csv"])
    print("OUTPUT:", result.output)
    if result.exception:
        import traceback
        traceback.print_exception(type(result.exception), result.exception, result.exception.__traceback__)
    assert result.exit_code == 0

if __name__ == "__main__":
    test_pipeline_run_command()

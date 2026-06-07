import os

with open("tests/unit/test_cli.py", "w") as f:
    f.write('''import pytest
from unittest.mock import patch, MagicMock
from click.testing import CliRunner
import sys

from src.cli.main import cli, main
from src.cli.display import (
    print_banner, print_success, print_error, print_warning,
    print_dataset_info, print_validation_report, print_transformation_run,
    print_anomaly_report, print_governance_record, print_lineage_graph,
    print_audit_events, print_report_metadata, print_pipeline_result
)
from src.common.exceptions import DataPipelineError
from src.common.models import *

@pytest.fixture
def runner():
    return CliRunner()

# Test main.py
def test_main_success(runner):
    with patch("src.cli.main.cli") as mock_cli:
        mock_cli.return_value = None
        # main() catches SystemExit normally if not standalone, but here we mocked cli
        main()

def test_main_datapipeline_error(runner):
    with patch("src.cli.main.cli") as mock_cli:
        mock_cli.side_effect = DataPipelineError("Test error", exit_code=42, remediation="Fix it")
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
''')

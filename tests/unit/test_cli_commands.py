import pytest
from click.testing import CliRunner
from src.cli.main import cli
from src.common.config import AppConfig

def test_cli_help():
    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "datapipeline" in result.output

def test_cli_ingest_help():
    runner = CliRunner()
    result = runner.invoke(cli, ["ingest", "--help"])
    assert result.exit_code == 0

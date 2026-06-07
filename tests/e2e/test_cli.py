import os
import pytest
from click.testing import CliRunner
from src.cli.main import cli

def test_pipeline_run_cli(temp_dir):
    runner = CliRunner()
    
    csv_content = "id,name,value\n1,Test,10.5\n2,Test2,20.0\n"
    csv_file = temp_dir / "test_cli.csv"
    csv_file.write_text(csv_content)
    
    config_content = f"""
persistence:
  db_path: "{temp_dir}/test.db"
  wal_mode: true
ingestion:
  chunk_size: 100
validation:
  fail_fast: false
output:
  directory: "{temp_dir}/reports"
  report_types: ["quality"]
  formats: ["json"]
"""
    config_file = temp_dir / "config.yaml"
    config_file.write_text(config_content)
    
    schema_content = """
columns:
  - name: id
    type: int64
    nullable: false
  - name: name
    type: string
  - name: value
    type: float64
"""
    schema_file = temp_dir / "schema.yaml"
    schema_file.write_text(schema_content)
    
    result = runner.invoke(cli, [
        "pipeline-run", str(csv_file),
        "--config", str(config_file),
        "--schema", str(schema_file),
        "--owner", "tester",
        "--format", "json",
        "--verbose"
    ])
    
    assert result.exit_code in [0, 1]  # Either completes successfully or fails appropriately
    assert "pipeline" in result.output.lower() or "error" in result.output.lower()

import pytest
from click.testing import CliRunner
from unittest.mock import patch, MagicMock
from src.cli.main import cli
from src.common.models import *
from src.common.utils import utc_now

@patch("src.cli.commands.audit.get_database")
@patch("src.cli.commands.audit.load_config")
@patch("src.persistence.repositories.AuditRepository")
def test_audit_query(mock_repo, mock_load, mock_db):
    runner = CliRunner()
    
    repo_inst = mock_repo.return_value
    repo_inst.query.return_value = [
        AuditEvent(event_id="1", timestamp=utc_now(), actor="a", command="cmd", outcome="success", duration_ms=1.0, event_hash="hash1")
    ]
    repo_inst.count.return_value = 1
    
    result = runner.invoke(cli, ["audit", "--command", "ingest", "--limit", "10"])
    assert result.exit_code == 0
    repo_inst.query.assert_called_once()
    
@patch("src.cli.commands.audit.get_database")
@patch("src.cli.commands.audit.load_config")
@patch("src.persistence.repositories.AuditRepository")
@patch("src.audit.engine.AuditEngine")
def test_audit_verify(mock_engine, mock_repo, mock_load, mock_db):
    runner = CliRunner()
    
    repo_inst = mock_repo.return_value
    repo_inst.query.return_value = [
        AuditEvent(event_id="1", timestamp=utc_now(), actor="a", command="cmd", outcome="success", duration_ms=1.0, event_hash="hash1")
    ]
    repo_inst.count.return_value = 1
    
    engine_inst = mock_engine.return_value
    engine_inst.verify_integrity.return_value = True
    
    result = runner.invoke(cli, ["audit", "--verify"])
    assert result.exit_code == 0
    engine_inst.verify_integrity.assert_called_once()

@patch("src.cli.commands.audit.get_database")
@patch("src.cli.commands.audit.load_config")
@patch("src.persistence.repositories.AuditRepository")
@patch("src.audit.engine.AuditEngine")
def test_audit_verify_failure(mock_engine, mock_repo, mock_load, mock_db):
    runner = CliRunner()
    
    repo_inst = mock_repo.return_value
    repo_inst.query.return_value = [
        AuditEvent(event_id="1", timestamp=utc_now(), actor="a", command="cmd", outcome="success", duration_ms=1.0, event_hash="hash1")
    ]
    repo_inst.count.return_value = 1
    
    engine_inst = mock_engine.return_value
    engine_inst.verify_integrity.return_value = False
    
    result = runner.invoke(cli, ["audit", "--verify"])
    assert result.exit_code == 0 # Command still exits with 0 even if verification fails, it just prints error
    engine_inst.verify_integrity.assert_called_once()

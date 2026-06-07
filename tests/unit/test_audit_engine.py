import pytest
from unittest.mock import MagicMock
from src.audit.engine import AuditEngine
from src.common.models import AuditEvent
from src.common.utils import utc_now

def test_audit_engine_record(mock_config, db_manager, mock_logger):
    engine = AuditEngine(mock_config, db_manager, mock_logger)
    
    event = engine.record(
        command="test.run",
        outcome="success",
        duration_ms=100.5,
        correlation_id="corr-123",
        session_id="session-1",
        stage="test_stage",
        actor="user1",
        param1="value1"
    )
    
    assert event.command == "test.run"
    assert event.outcome == "success"
    assert event.duration_ms == 100.5
    assert event.correlation_id == "corr-123"
    assert event.session_id == "session-1"
    assert event.stage == "test_stage"
    assert event.actor == "user1"
    assert event.parameters["param1"] == "value1"
    assert event.event_hash != ""

def test_audit_engine_query(mock_config, db_manager, mock_logger):
    engine = AuditEngine(mock_config, db_manager, mock_logger)
    
    engine.record("cmd1", "success", 10.0, "c1", actor="u1")
    engine.record("cmd2", "failure", 20.0, "c2", actor="u1")
    engine.record("cmd3", "success", 30.0, "c3", actor="u2")
    
    res = engine.query_events(actor="u1")
    assert len(res) == 2
    
    res2 = engine.query_events(command="cmd2")
    assert len(res2) == 1
    assert res2[0].outcome == "failure"

def test_audit_engine_get_summary(mock_config, db_manager, mock_logger):
    engine = AuditEngine(mock_config, db_manager, mock_logger)
    
    engine.record("cmd", "success", 10.0, "c1", stage="stage1")
    engine.record("cmd", "failure", 20.0, "c1", stage="stage2")
    
    summary = engine.get_summary("c1")
    assert summary["correlation_id"] == "c1"
    assert summary["event_count"] == 2
    assert summary["outcomes"] == {"success": 1, "failure": 1}
    assert summary["commands"] == ["cmd"]
    assert summary["total_duration_ms"] == 30.0
    assert summary["average_duration_ms"] == 15.0
    assert summary["stages"] == ["stage1", "stage2"]
    assert summary["failure_count"] == 1
    assert summary["has_failures"] is True

def test_audit_engine_verify_integrity(mock_config, db_manager, mock_logger):
    engine = AuditEngine(mock_config, db_manager, mock_logger)
    
    event = engine.record("cmd", "success", 10.0, "c1")
    assert engine.verify_integrity(event) is True
    
    event.outcome = "failure"
    assert engine.verify_integrity(event) is False

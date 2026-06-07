import pytest
from unittest.mock import MagicMock
import uuid
from src.reporting.generators.quality_report import QualityReportGenerator
from src.reporting.generators.audit_report import AuditReportGenerator
from src.reporting.generators.governance_report import GovernanceReportGenerator
from src.reporting.generators.lineage_report import LineageReportGenerator
from src.common.models import *
from src.common.utils import utc_now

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
        columns=["a", "b"]
    )

def dummy_validation_report():
    return ValidationReport(
        dataset_id=str(uuid.uuid4()),
        schema_name="schema",
        passed=True,
        total_rules=1,
        rules_passed=1,
        rules_failed=0,
        rule_results=[RuleResult(rule_name="r1", rule_type=RuleType.QUALITY, passed=True, severity=Severity.ERROR, message="msg", failed_count=0, total_count=10)],
        quality_score=QualityScore(overall_score=100.0, completeness=100.0, consistency=100.0, uniqueness=100.0, validity=100.0, accuracy=100.0, timeliness=100.0)
    )

def dummy_gov_record():
    return GovernanceRecord(
        dataset_id=str(uuid.uuid4()),
        owner="owner",
        steward="steward",
        domain="domain",
        classification=DataClassification.PUBLIC,
        lifecycle_state=LifecycleState.ACTIVE,
        tags=["tag1"],
        compliance_notes=""
    )

def test_quality_report_generator():
    mock_val_repo = MagicMock()
    mock_dataset_repo = MagicMock()
    gen = QualityReportGenerator(mock_val_repo, mock_dataset_repo)
    result = gen.generate(dummy_dataset(), dummy_validation_report())
    assert "dataset_info" in result
    assert "quality_score" in result
    assert result["dataset_info"]["name"] == "test"

def test_audit_report_generator():
    gen = AuditReportGenerator()
    events = [
        AuditEvent(event_id="1", timestamp=utc_now(), actor="a", command="cmd", outcome="success", duration_ms=10.0, event_hash="h1")
    ]
    result = gen.generate(events)
    assert result["total_events"] == 1
    assert result["average_duration_ms"] == 10.0

def test_governance_report_generator():
    gen = GovernanceReportGenerator()
    result = gen.generate(dummy_dataset(), dummy_gov_record(), {"is_compliant": True})
    assert result["ownership"]["owner"] == "owner"
    assert result["compliance_status"]["is_compliant"] is True

def test_lineage_report_generator():
    gen = LineageReportGenerator()
    graph = MagicMock()
    graph.get_depth.return_value = 2
    graph.to_mermaid.return_value = "graph TD;"
    graph.to_dict.return_value = {"node_count": 0, "edge_count": 0, "depth": 2, "nodes": [], "edges": []}
    
    result = gen.generate(dummy_dataset(), graph, [])
    assert result["mermaid_diagram"] == "graph TD;"
    assert result["lineage_depth"] == 2

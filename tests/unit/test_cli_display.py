import pytest
from unittest.mock import MagicMock
from src.cli.display import *
from src.common.models import *
from src.common.utils import utc_now

def test_print_dataset_info(capsys):
    ds = Dataset(dataset_id="1", name="test", source_path="path", row_count=10, column_count=2, file_size_bytes=100)
    print_dataset_info(ds)
    out, _ = capsys.readouterr()
    assert "test" in out
    
def test_print_validation_report(capsys):
    rep = ValidationReport(dataset_id="1", passed=False, total_rules=1, rules_passed=0, rules_failed=1, rule_results=[
        RuleResult(rule_name="r1", rule_type=RuleType.QUALITY, passed=False, severity=Severity.ERROR, failed_count=1, total_count=1)
    ], quality_score=QualityScore(overall=1.0))
    print_validation_report(rep)
    out, _ = capsys.readouterr()
    assert "FAILED" in out
    
def test_print_anomaly_report(capsys):
    rep = AnomalyReport(dataset_id="1", findings=[
        AnomalyFinding(category=AnomalyCategory.STATISTICAL, detector_name="d1", severity=Severity.ERROR, description="desc")
    ], total_findings=1, critical_count=0, error_count=1, warning_count=0)
    print_anomaly_report(rep)
    out, _ = capsys.readouterr()
    assert "desc" in out

def test_print_governance_record(capsys):
    rec = GovernanceRecord(dataset_id="1", owner="me", steward="you", domain="test", classification=DataClassification.PUBLIC)
    print_governance_record(rec, {"is_compliant": True})
    out, _ = capsys.readouterr()
    assert "me" in out
    
def test_print_pipeline_result(capsys):
    res = PipelineResult(dataset_id="1", dataset_name="test", status=PipelineStatus.SUCCESS, stages=[
        StageResult(stage=PipelineStage.INGEST, status=PipelineStatus.SUCCESS, duration_ms=10.0)
    ])
    print_pipeline_result(res, MagicMock())
    out, _ = capsys.readouterr()
    assert "test" in out
    assert "ingest" in out

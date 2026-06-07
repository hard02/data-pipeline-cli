import pytest
from src.reporting.formatters.json_formatter import JsonFormatter
from src.reporting.formatters.csv_formatter import CsvFormatter
from src.reporting.formatters.markdown_formatter import MarkdownFormatter
from src.reporting.formatters.html_formatter import HtmlFormatter

def test_json_formatter():
    formatter = JsonFormatter()
    data = {"key": "value"}
    result = formatter.format(data, "quality")
    assert '"key": "value"' in result

def test_csv_formatter():
    formatter = CsvFormatter()
    data = {
        "dataset_info": {"id": "123", "name": "test"},
        "quality_score": {"overall": 100},
        "rule_results": [{"rule": "not_null", "passed": True}]
    }
    result = formatter.format(data, "quality")
    assert "rule_name,rule_type,passed,severity,failed_count,pass_rate,message" in result
    assert "True" in result

def test_markdown_formatter():
    formatter = MarkdownFormatter()
    data = {
        "dataset_info": {"dataset_id": "123", "name": "test", "rows": 10},
        "quality_score": {
            "overall": {"score": 1.0, "percentage": 100, "label": "A"},
            "completeness": {"score": 1.0, "percentage": 100, "label": "A"},
            "validity": {"score": 1.0, "percentage": 100, "label": "A"},
            "consistency": {"score": 1.0, "percentage": 100, "label": "A"},
            "uniqueness": {"score": 1.0, "percentage": 100, "label": "A"}
        },
        "rule_results": [{"rule_name": "not_null", "rule_type": "missing", "severity": "error", "passed": True}]
    }
    result = formatter.format(data, "quality")
    assert "Quality Report" in result
    assert "123" in result

def test_html_formatter():
    formatter = HtmlFormatter()
    data = {
        "dataset_info": {"dataset_id": "123", "name": "test", "rows": 10},
        "quality_score": {
            "overall": {"score": 1.0, "percentage": 100, "label": "A"},
            "completeness": {"score": 1.0, "percentage": 100, "label": "A"},
            "validity": {"score": 1.0, "percentage": 100, "label": "A"},
            "consistency": {"score": 1.0, "percentage": 100, "label": "A"},
            "uniqueness": {"score": 1.0, "percentage": 100, "label": "A"}
        },
        "rule_results": [{"rule_name": "not_null", "rule_type": "missing", "severity": "error", "passed": True}],
        "recommendations": ["Fix stuff"]
    }
    result = formatter.format(data, "quality")
    assert "<html" in result
    assert "100" in result
    
def test_markdown_formatter_governance():
    formatter = MarkdownFormatter()
    data = {
        "dataset_info": {"dataset_id": "123", "name": "test"},
        "ownership": {"owner": "test_owner", "steward": "test_steward"},
        "lifecycle": {"state": "active"},
        "compliance_status": {"is_compliant": True}
    }
    result = formatter.format(data, "governance")
    assert "Governance Report" in result
    assert "test_owner" in result

def test_html_formatter_governance():
    formatter = HtmlFormatter()
    data = {
        "dataset_info": {"dataset_id": "123", "name": "test"},
        "ownership": {"owner": "test_owner", "steward": "test_steward"},
        "lifecycle": {"state": "active"},
        "compliance_status": {"is_compliant": True}
    }
    result = formatter.format(data, "governance")
    assert "<html" in result
    assert "test_owner" in result

def test_csv_formatter_audit():
    formatter = CsvFormatter()
    data = {
        "events": [{"timestamp": "2023-01-01", "actor": "user1", "command": "cmd", "outcome": "success", "duration_ms": 10.0}]
    }
    result = formatter.format(data, "audit")
    assert "user1,cmd,success" in result

def test_html_formatter_audit():
    formatter = HtmlFormatter()
    data = {
        "dataset_info": {"dataset_id": "123", "name": "test"},
        "metrics": {"average_duration_ms": 10.0},
        "events": [{"timestamp": "2023-01-01", "actor": "user1", "command": "cmd", "outcome": "success", "duration_ms": 10.0}]
    }
    result = formatter.format(data, "audit")
    assert "<html" in result

def test_html_formatter_lineage():
    formatter = HtmlFormatter()
    data = {
        "dataset_info": {"dataset_id": "123", "name": "test"},
        "graph_summary": {"node_count": 2, "edge_count": 1, "depth": 2},
        "lineage_records": [{"source_dataset_id": "a", "target_dataset_id": "b", "operation": "copy"}],
        "mermaid_diagram": "graph TD;"
    }
    result = formatter.format(data, "lineage")
    assert "<html" in result


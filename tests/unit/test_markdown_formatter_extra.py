import pytest
from src.reporting.formatters.markdown_formatter import MarkdownFormatter
from src.common.models import *

def test_markdown_formatter_all_types():
    formatter = MarkdownFormatter()
    
    quality_data = {
        "dataset_info": {"dataset_id": "1", "name": "d1", "rows": 10},
        "quality_score": {
            "overall": {"score": 1.0, "percentage": 100},
            "completeness": {"score": 1.0, "percentage": 100},
            "validity": {"score": 1.0, "percentage": 100},
            "consistency": {"score": 1.0, "percentage": 100},
            "uniqueness": {"score": 1.0, "percentage": 100}
        },
        "rule_results": [{"rule_name": "r1", "rule_type": "type", "severity": "error", "passed": True}],
        "recommendations": ["Do this"]
    }
    
    md = formatter.format(quality_data, "quality")
    assert "Quality" in md
    
    gov_data = {
        "dataset_info": {"dataset_id": "1", "name": "d1"},
        "ownership": {"owner": "me", "steward": "you", "domain": "sales", "classification": "public"},
        "lifecycle": {"state": "active"},
        "compliance_status": {"is_compliant": True, "has_owner": True, "has_steward": True, "has_domain": True, "has_classification": True},
        "recommendations": []
    }
    
    md_gov = formatter.format(gov_data, "governance")
    assert "Governance" in md_gov
    
    audit_data = {
        "dataset_info": {"dataset_id": "1", "name": "d1"},
        "total_events": 5,
        "metrics": {"average_duration_ms": 10.5},
        "by_outcome": {"SUCCESS": 5},
        "by_command": {"ingest": {"count": 5, "avg_duration_ms": 2.0}},
        "events": [{"timestamp": "now", "actor": "me", "command": "cmd", "outcome": "SUCCESS", "duration_ms": 1.0}],
        "failure_details": []
    }
    
    md_audit = formatter.format(audit_data, "audit")
    assert "Audit" in md_audit
    
    lineage_data = {
        "dataset_info": {"dataset_id": "1", "name": "d1"},
        "graph_summary": {"node_count": 2, "edge_count": 1, "depth": 1},
        "lineage_records": [{"source_dataset_id": "a", "target_dataset_id": "b", "operation": "op", "executed_by": "me", "stage": "ingest", "timestamp": "now"}],
        "mermaid_diagram": "graph TD;"
    }
    
    md_lin = formatter.format(lineage_data, "lineage")
    assert "Lineage" in md_lin

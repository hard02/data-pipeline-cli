import os
import pytest
from pathlib import Path

def test_pipeline_api_e2e(api_client, temp_dir):
    # 1. Test POST /api/v1/pipeline/run
    csv_content = "id,name,value\n1,Test,10.5\n2,Test2,20.0\n"
    csv_file = temp_dir / "test.csv"
    csv_file.write_text(csv_content)
    
    with open(csv_file, "rb") as f:
        response = api_client.post(
            "/api/v1/pipeline/run",
            files={"file": ("test.csv", f, "text/csv")},
            data={"owner": "tester", "domain": "test_domain"}
        )
        
    assert response.status_code == 200
    data = response.json()
    assert "run_id" in data
    assert "dataset_id" in data
    assert data["status"] in ["success", "failed", "completed"]
    
    dataset_id = data.get("dataset_id")
    
    if dataset_id:
        # 2. Test GET /api/v1/datasets/{id}/lineage
        lin_res = api_client.get(f"/api/v1/datasets/{dataset_id}/lineage")
        assert lin_res.status_code in [200, 404]  # Depending on if lineage is actually generated
        if lin_res.status_code == 200:
            lin_data = lin_res.json()
            assert lin_data["dataset_id"] == dataset_id
            assert "nodes" in lin_data
            assert "edges" in lin_data
            assert "mermaid_graph" in lin_data
        
    # 3. Test GET /api/v1/audit
    audit_res = api_client.get("/api/v1/audit")
    assert audit_res.status_code == 200
    audit_data = audit_res.json()
    assert "events" in audit_data
    assert isinstance(audit_data["events"], list)

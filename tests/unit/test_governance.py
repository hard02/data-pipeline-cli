import pytest
from unittest.mock import MagicMock
from src.governance.metadata import MetadataManager
from src.governance.stewardship import StewardshipService
from src.common.models import *
from src.common.utils import utc_now

def test_metadata_manager_save():
    repo = MagicMock()
    logger = MagicMock()
    manager = MetadataManager(repo, logger)
    
    rec = manager.save_governance("1", "owner", "steward", "domain", "public", "active", ["tag1"], "corr1")
    assert rec.owner == "owner"
    repo.save.assert_called_once()
    
def test_metadata_manager_get_list():
    repo = MagicMock()
    logger = MagicMock()
    manager = MetadataManager(repo, logger)
    
    manager.get_governance("1")
    repo.find_by_dataset.assert_called_with("1")
    
    manager.list_governance()
    repo.list_all.assert_called_once()
    
def test_metadata_manager_update_lifecycle():
    repo = MagicMock()
    logger = MagicMock()
    manager = MetadataManager(repo, logger)
    
    old_rec = GovernanceRecord(governance_id="g1", dataset_id="1", owner="o", steward="s", domain="d", classification=DataClassification.PUBLIC, lifecycle_state=LifecycleState.ACTIVE, tags=["tag"], compliance_notes="notes", created_at=utc_now(), updated_at=utc_now(), correlation_id="c1")
    repo.find_by_dataset.return_value = old_rec
    
    manager.update_lifecycle("1", "archived")
    repo.save.assert_called_once()
    
def test_stewardship_service():
    repo = MagicMock()
    logger = MagicMock()
    service = StewardshipService(repo, logger)
    
    old_rec = GovernanceRecord(governance_id="g1", dataset_id="1", owner="o", steward="", domain="d", classification=DataClassification.PUBLIC, lifecycle_state=LifecycleState.ACTIVE, tags=["tag"], compliance_notes="notes", created_at=utc_now(), updated_at=utc_now(), correlation_id="c1")
    repo.find_by_dataset.return_value = old_rec
    
    rec = service.assign_steward("1", "stewie", "c1")
    assert rec.steward == "stewie"
    repo.save.assert_called_once()
    
    service.get_steward("1")
    
    comp = service.compliance_check(old_rec)
    assert comp["is_compliant"] is False
    assert comp["has_owner"] is True
    assert comp["has_steward"] is False
    
    comp2 = service.compliance_check(GovernanceRecord(governance_id="g2", dataset_id="2", owner="o", steward="s", domain="d", classification=DataClassification.PUBLIC, lifecycle_state=LifecycleState.ACTIVE, tags=["tag"], compliance_notes="notes", created_at=utc_now(), updated_at=utc_now(), correlation_id="c1"))
    assert comp2["is_compliant"] is True
    
    summ = service.generate_stewardship_summary([old_rec])
    assert "total_records" in summ
    assert summ["total_records"] == 1

import pytest

from src.governance.engine import GovernanceEngine
from src.common.models import GovernanceRecord
from src.common.exceptions import MissingOwnerError
from src.persistence.repositories import GovernanceRepository, AuditRepository

def test_governance_engine_success(db_manager, mock_logger, mock_config, mock_dataset):
    engine = GovernanceEngine(
        config=mock_config,
        db=db_manager,
        logger=mock_logger
    )
    gov_repo = GovernanceRepository(db_manager)
    audit_repo = AuditRepository(db_manager)

    # By default require_owner is usually false or we're providing an owner via config
    correlation_id = "test-corr-id"

    record = engine.run(
        dataset=mock_dataset,
        correlation_id=correlation_id,
        owner="test-owner-explicit"
    )

    # Verify return type and values
    assert isinstance(record, GovernanceRecord)
    assert record.owner == "test-owner-explicit"
    assert record.dataset_id == mock_dataset.dataset_id

    # Verify record was saved to DB
    fetched_record = gov_repo.find_by_dataset(record.dataset_id)
    assert fetched_record is not None
    assert fetched_record.owner == "test-owner-explicit"

    # Verify audit event
    events = audit_repo.query()
    # Find event for governance
    gov_events = [e for e in events if e.stage == "governance"]
    assert len(gov_events) == 1
    assert gov_events[0].outcome == "success"

def test_governance_engine_missing_owner(db_manager, mock_logger, mock_config, mock_dataset):
    # Modify config to require owner, and clear default owner
    mock_config.governance.require_owner = True
    mock_config.governance.owner = ""

    engine = GovernanceEngine(
        config=mock_config,
        db=db_manager,
        logger=mock_logger
    )

    with pytest.raises(MissingOwnerError):
        engine.run(
            dataset=mock_dataset,
            correlation_id="test-corr-id",
            owner=""  # No owner provided
        )

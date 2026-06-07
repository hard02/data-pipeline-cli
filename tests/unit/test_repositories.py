import pytest
from datetime import datetime
import json
import uuid

from src.persistence.repositories import (
    DatasetRepository, AuditRepository, LineageRepository,
    GovernanceRepository, ValidationRepository, ReportRepository,
    TransformationRepository
)
from src.common.models import (
    Dataset, AuditEvent, LineageRecord, PipelineStage,
    GovernanceRecord, DataClassification, LifecycleState,
    ValidationReport, QualityScore, RuleResult,
    ReportMetadata, ReportType, ReportFormat,
    TransformationRun, TransformStatus, TransformStep, Severity, RuleType
)
from src.common.utils import utc_now

def test_dataset_repository(db_manager):
    repo = DatasetRepository(db_manager)
    ds = Dataset(
        dataset_id=str(uuid.uuid4()),
        name="test_dataset",
        source_path="/path",
        version="1",
        row_count=10,
        column_count=2,
        file_size_bytes=100,
        file_hash="hash",
        columns=["a", "b"],
        ingested_at=utc_now(),
        ingested_by="user",
        correlation_id=str(uuid.uuid4())
    )
    repo.save(ds)
    
    found = repo.find_by_id(ds.dataset_id)
    assert found is not None
    assert found.dataset_id == ds.dataset_id
    
    found_paths = repo.find_by_source_path("/path")
    assert len(found_paths) == 1
    assert found_paths[0].dataset_id == ds.dataset_id

    all_d = repo.list_all()
    assert len(all_d) >= 1

    # find_by_id not found
    assert repo.find_by_id("missing") is None


def test_audit_repository(db_manager):
    repo = AuditRepository(db_manager)
    event = AuditEvent(
        event_id=str(uuid.uuid4()),
        timestamp=utc_now(),
        actor="user",
        command="ingest",
        parameters={"path": "v"},
        outcome="success",
        duration_ms=10.0,
        correlation_id=str(uuid.uuid4()),
        session_id="session1",
        error_message="",
        error_type="",
        stage="ingestion",
        event_hash="hash1"
    )
    repo.save(event)
    
    events = repo.query(actor="user", command="ingest", outcome="success", limit=10)
    assert len(events) == 1
    assert events[0].event_id == event.event_id

    assert repo.count() >= 1


def test_lineage_repository(db_manager):
    repo = LineageRepository(db_manager)
    record = LineageRecord(
        lineage_id=str(uuid.uuid4()),
        source_dataset_id="source1",
        target_dataset_id="target1",
        operation="transform",
        operation_params={"p": "v"},
        executed_by="user",
        executed_at=utc_now(),
        correlation_id="corr1",
        stage=PipelineStage.TRANSFORM
    )
    repo.save(record)
    
    edges_s = repo.find_by_source("source1")
    assert len(edges_s) == 1
    
    edges_t = repo.find_by_target("target1")
    assert len(edges_t) == 1

    edges_c = repo.find_by_correlation("corr1")
    assert len(edges_c) == 1
    
    edges_a = repo.list_all()
    assert len(edges_a) >= 1


def test_governance_repository(db_manager):
    repo = GovernanceRepository(db_manager)
    record = GovernanceRecord(
        governance_id=str(uuid.uuid4()),
        dataset_id=str(uuid.uuid4()),
        owner="owner",
        steward="steward",
        domain="domain",
        classification=DataClassification.PUBLIC,
        lifecycle_state=LifecycleState.ACTIVE,
        tags=["tag1"],
        compliance_notes="notes",
        created_at=utc_now(),
        updated_at=utc_now(),
        correlation_id=str(uuid.uuid4())
    )
    repo.save(record)
    
    found = repo.find_by_dataset(record.dataset_id)
    assert found is not None
    assert found.governance_id == record.governance_id

    all_r = repo.list_all()
    assert len(all_r) >= 1


def test_validation_repository(db_manager):
    repo = ValidationRepository(db_manager)
    report = ValidationReport(
        validation_id=str(uuid.uuid4()),
        dataset_id=str(uuid.uuid4()),
        schema_name="schema",
        passed=True,
        total_rules=1,
        rules_passed=1,
        rules_failed=0,
        quality_score=QualityScore(overall_score=100.0, completeness=100.0, consistency=100.0, accuracy=100.0, timeliness=100.0, validity=100.0, uniqueness=100.0),
        rule_results=[RuleResult(rule_name="r1", rule_type=RuleType.QUALITY, severity=Severity.ERROR, passed=True, column="c1")],
        executed_at=utc_now(),
        duration_ms=10,
        correlation_id=str(uuid.uuid4())
    )
    repo.save(report)
    
    found = repo.find_latest_by_dataset(report.dataset_id)
    assert found is not None
    assert found.validation_id == report.validation_id


def test_report_repository(db_manager):
    repo = ReportRepository(db_manager)
    meta = ReportMetadata(
        report_id=str(uuid.uuid4()),
        dataset_id=str(uuid.uuid4()),
        report_type=ReportType.QUALITY,
        format=ReportFormat.JSON,
        content_path="/path/to/report",
        generated_at=utc_now(),
        generated_by="user",
        size_bytes=100,
        correlation_id=str(uuid.uuid4())
    )
    repo.save(meta)
    
    found_list = repo.find_by_dataset(meta.dataset_id)
    assert len(found_list) == 1
    assert found_list[0].report_id == meta.report_id


def test_transformation_repository(db_manager):
    repo = TransformationRepository(db_manager)
    run = TransformationRun(
        transformation_id=str(uuid.uuid4()),
        dataset_id=str(uuid.uuid4()),
        input_hash="hash_in",
        output_hash="hash_out",
        steps=[TransformStep(transform_name="s1", params={"p": "v"})],
        status=TransformStatus.SUCCESS,
        started_at=utc_now(),
        completed_at=utc_now(),
        duration_ms=10,
        correlation_id=str(uuid.uuid4()),
        output_path="/path/out"
    )
    repo.save(run)
    
    found = repo.find_latest_by_dataset(run.dataset_id)
    assert found is not None
    assert found.transformation_id == run.transformation_id


def test_missing_repositories(db_manager):
    assert GovernanceRepository(db_manager).find_by_dataset("nonexistent") is None
    assert ValidationRepository(db_manager).find_latest_by_dataset("nonexistent") is None
    assert TransformationRepository(db_manager).find_latest_by_dataset("nonexistent") is None

def test_transformation_repository_save_without_completed_at(db_manager):
    repo = TransformationRepository(db_manager)
    run = TransformationRun(
        transformation_id=str(uuid.uuid4()),
        dataset_id=str(uuid.uuid4()),
        input_hash="hash_in",
        output_hash="hash_out",
        steps=[],
        status=TransformStatus.RUNNING,
        started_at=utc_now(),
        completed_at=None,
        duration_ms=10,
        correlation_id=str(uuid.uuid4()),
        output_path="/path/out"
    )
    repo.save(run)
    
    found = repo.find_latest_by_dataset(run.dataset_id)
    assert found is not None
    assert found.completed_at is None

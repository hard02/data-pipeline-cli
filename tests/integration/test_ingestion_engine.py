import pytest
import pandas as pd
from pathlib import Path

from src.ingestion.ingestor import DataIngestor
from src.persistence.repositories import AuditRepository, DatasetRepository
from src.common.models import Dataset

def test_data_ingestor_success(db_manager, mock_logger, mock_config, temp_dir):
    # Create a small CSV file
    csv_file = temp_dir / "test_data.csv"
    csv_file.write_text("id,name,value\n1,foo,10.5\n2,bar,20.0\n")

    audit_repo = AuditRepository(db_manager)
    dataset_repo = DatasetRepository(db_manager)

    ingestor = DataIngestor(
        db=db_manager,
        audit_repo=audit_repo,
        dataset_repo=dataset_repo,
        logger=mock_logger
    )

    dataset, df = ingestor.ingest(
        file_path=csv_file,
        config=mock_config,
        dataset_name="test_data",
    )

    # Verify the Dataset model
    assert isinstance(dataset, Dataset)
    assert dataset.name == "test_data"
    assert dataset.row_count == 2
    assert dataset.column_count == 3
    assert len(dataset.columns) == 3

    # Verify the DataFrame
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 2
    assert list(df.columns) == ["id", "name", "value"]

    # Verify that it is saved to DatasetRepository
    fetched_dataset = dataset_repo.find_by_id(dataset.dataset_id)
    assert fetched_dataset is not None
    assert fetched_dataset.name == "test_data"

    # Verify audit event is saved
    events = audit_repo.query()
    assert len(events) >= 1
    assert any(e.command == "ingest" and e.outcome == "success" for e in events)

def test_data_ingestor_failure(db_manager, mock_logger, mock_config, temp_dir):
    # Pass a non-existent file to trigger failure
    missing_file = temp_dir / "does_not_exist.csv"

    audit_repo = AuditRepository(db_manager)
    dataset_repo = DatasetRepository(db_manager)

    ingestor = DataIngestor(
        db=db_manager,
        audit_repo=audit_repo,
        dataset_repo=dataset_repo,
        logger=mock_logger
    )

    with pytest.raises(Exception):
        ingestor.ingest(
            file_path=missing_file,
            config=mock_config,
        )

    # Verify audit event for failure is saved
    events = audit_repo.query()
    assert any(e.command == "ingest" and e.outcome == "failure" for e in events)

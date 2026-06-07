"""Global pytest fixtures for DataPipeline CLI."""

from __future__ import annotations

import tempfile
import uuid
from pathlib import Path

import pytest
import pandas as pd
from fastapi.testclient import TestClient

from src.common.config import AppConfig, OutputConfig, IngestionConfig, ValidationConfig, TransformationConfig, AnomalyConfig, GovernanceConfig, PersistenceConfig
from src.persistence.database import DatabaseManager
from src.observability.logger import PipelineLogger
from src.common.models import Dataset
from src.common.utils import utc_now
from src.api.main import app
from src.api.dependencies import get_db_manager, get_app_config


@pytest.fixture
def temp_dir():
    """Provides a temporary directory that is cleaned up after the test."""
    with tempfile.TemporaryDirectory() as td:
        yield Path(td)


@pytest.fixture
def mock_config(temp_dir):
    """Provides a default AppConfig with paths pointing to the temporary directory."""
    return AppConfig(
        persistence=PersistenceConfig(
            db_path=str(temp_dir / "test.db"),
            wal_mode=True,
            sync_mode="NORMAL",
        ),
        ingestion=IngestionConfig(
            chunk_size=1000,
            encoding="utf-8",
        ),
        validation=ValidationConfig(
            strict=False,
        ),
        transformation=TransformationConfig(
            steps=[],
        ),
        anomaly=AnomalyConfig(
            enabled_detectors=["zscore", "null_spike"],
            zscore_threshold=3.0,
            null_spike_threshold=0.5,
        ),
        governance=GovernanceConfig(
            owner="test-owner",
            steward="test-steward",
            domain="test-domain",
            classification="internal",
        ),
        output=OutputConfig(
            directory=str(temp_dir / "reports"),
            report_types=["quality", "governance"],
            formats=["json"],
        ),
    )


@pytest.fixture
def db_manager(mock_config):
    """Provides an initialized DatabaseManager."""
    db = DatabaseManager(mock_config.persistence.db_path)
    db.initialise()
    yield db


@pytest.fixture
def mock_logger():
    """Provides a PipelineLogger."""
    return PipelineLogger(module="test", console_logs=False)


@pytest.fixture
def mock_dataset():
    """Provides a sample Dataset model."""
    return Dataset(
        dataset_id=str(uuid.uuid4()),
        name="test_data",
        source_path="/fake/path.csv",
        version="1.0.0",
        row_count=100,
        column_count=2,
        file_size_bytes=1024,
        file_hash="fakehash",
        columns=["id", "value"],
        ingested_at=utc_now(),
        ingested_by="test-user",
        correlation_id=str(uuid.uuid4()),
    )


@pytest.fixture
def sample_dataframe():
    """Provides a sample pandas DataFrame."""
    return pd.DataFrame({
        "id": range(1, 101),
        "value": [float(x) for x in range(1, 101)],
        "category": ["A" if x % 2 == 0 else "B" for x in range(1, 101)]
    })


@pytest.fixture
def api_client(db_manager, mock_config):
    """Provides a FastAPI TestClient with dependency overrides."""
    app.dependency_overrides[get_db_manager] = lambda: db_manager
    app.dependency_overrides[get_app_config] = lambda: mock_config
    
    with TestClient(app) as client:
        yield client
        
    app.dependency_overrides.clear()

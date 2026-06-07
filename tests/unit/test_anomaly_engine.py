import pytest
import pandas as pd
from unittest.mock import MagicMock, patch

from src.anomaly.engine import AnomalyEngine
from src.anomaly.registry import AnomalyRegistry
from src.anomaly.detectors.base_detector import BaseDetector
from src.common.config import AppConfig, AnomalyConfig
from src.common.models import Dataset, AnomalyFinding, AnomalyCategory, Severity
from src.common.exceptions import AnomalyError, DetectorNotFoundError
from src.observability.logger import PipelineLogger
from src.persistence.database import DatabaseManager

# --- Registry Tests ---

class DummyDetector1(BaseDetector):
    @property
    def detector_name(self) -> str: return "dummy1"
    @property
    def category(self) -> AnomalyCategory: return AnomalyCategory.STATISTICAL
    def detect(self, df, config): return []

class DummyDetector2(BaseDetector):
    @property
    def detector_name(self) -> str: return "dummy1" # Same name to trigger error
    @property
    def category(self) -> AnomalyCategory: return AnomalyCategory.STATISTICAL
    def detect(self, df, config): return []

def test_registry_singleton():
    AnomalyRegistry.reset()
    reg1 = AnomalyRegistry.get_instance()
    reg2 = AnomalyRegistry.get_instance()
    assert reg1 is reg2

def test_registry_register_and_get():
    AnomalyRegistry.reset()
    reg = AnomalyRegistry.get_instance()
    reg.register(DummyDetector1)
    
    assert reg.has("dummy1")
    assert reg.get("dummy1") is DummyDetector1

def test_registry_register_duplicate_name_error():
    AnomalyRegistry.reset()
    reg = AnomalyRegistry.get_instance()
    reg.register(DummyDetector1)
    
    with pytest.raises(AnomalyError):
        reg.register(DummyDetector2)

def test_registry_get_not_found():
    AnomalyRegistry.reset()
    reg = AnomalyRegistry.get_instance()
    with pytest.raises(DetectorNotFoundError):
        reg.get("non_existent")

def test_registry_list_and_names():
    AnomalyRegistry.reset()
    reg = AnomalyRegistry.get_instance()
    reg.register(DummyDetector1)
    
    names = reg.names()
    assert "dummy1" in names
    
    lst = reg.list_detectors()
    assert any(d["name"] == "dummy1" for d in lst)
    assert len(reg) == len(names)
    assert "AnomalyRegistry(registered=" in repr(reg)

# --- Engine Tests ---

class MockFailingDetector(BaseDetector):
    @property
    def detector_name(self) -> str: return "failing"
    @property
    def category(self) -> AnomalyCategory: return AnomalyCategory.STATISTICAL
    def detect(self, df, config): raise ValueError("Crash!")

class MockSuccessDetector(BaseDetector):
    @property
    def detector_name(self) -> str: return "success"
    @property
    def category(self) -> AnomalyCategory: return AnomalyCategory.STATISTICAL
    def detect(self, df, config):
        return [
            AnomalyFinding(
                column="col", category=self.category, detector_name=self.detector_name,
                severity=Severity.CRITICAL, description="desc", metric_value=1.0,
                threshold_value=1.0, affected_rows=1, recommended_action="act"
            )
        ]

@pytest.fixture
def mock_app_config():
    config = MagicMock(spec=AppConfig)
    config.anomaly = AnomalyConfig(enabled_detectors=["success", "failing", "unregistered"])
    return config

@pytest.fixture
def mock_dataset():
    ds = MagicMock(spec=Dataset)
    ds.dataset_id = "ds_123"
    ds.name = "test_ds"
    return ds

@pytest.fixture
def mock_logger():
    logger = MagicMock(spec=PipelineLogger)
    logger.with_correlation.return_value = logger
    return logger

@pytest.fixture
def mock_db():
    return MagicMock(spec=DatabaseManager)

def test_anomaly_engine_detect(mock_app_config, mock_dataset, mock_db, mock_logger):
    AnomalyRegistry.reset()
    reg = AnomalyRegistry.get_instance()
    reg.register(MockSuccessDetector)
    reg.register(MockFailingDetector)
    
    engine = AnomalyEngine(config=mock_app_config, db=mock_db, logger=mock_logger)
    
    df = pd.DataFrame({"col": [1]})
    report = engine.detect(df, mock_dataset, "corr_123")
    
    assert report.total_findings == 1
    assert report.critical_count == 1
    assert report.error_count == 0
    assert report.warning_count == 0
    
    # Assert logger captured the warning for unregistered
    mock_logger.warning.assert_any_call("Detector 'unregistered' is not registered — skipping.", detector="unregistered")
    
    # Assert logger captured error for failing detector
    mock_logger.error.assert_any_call("Detector 'failing' raised an unexpected error", detector="failing", error="Crash!")

def test_anomaly_engine_audit_repo_failure(mock_app_config, mock_dataset, mock_db, mock_logger):
    AnomalyRegistry.reset()
    reg = AnomalyRegistry.get_instance()
    reg.register(MockSuccessDetector)
    
    # Adjust config so it only runs success
    mock_app_config.anomaly.enabled_detectors = ["success"]
    
    engine = AnomalyEngine(config=mock_app_config, db=mock_db, logger=mock_logger)
    
    # Force audit repo to throw an exception
    engine._audit_repo.save = MagicMock(side_effect=RuntimeError("DB down"))
    
    df = pd.DataFrame({"col": [1]})
    report = engine.detect(df, mock_dataset, "corr_123")
    
    # Should not crash and still return report
    assert report.total_findings == 1
    mock_logger.warning.assert_any_call("Failed to persist anomaly audit event", error="DB down")

def test_anomaly_engine_record_audit_outcomes(mock_app_config, mock_dataset, mock_db, mock_logger):
    AnomalyRegistry.reset()
    reg = AnomalyRegistry.get_instance()
    engine = AnomalyEngine(config=mock_app_config, db=mock_db, logger=mock_logger)
    
    report = MagicMock()
    report.critical_count = 0
    report.error_count = 1
    report.warning_count = 0
    report.total_findings = 1
    
    engine._audit_repo.save = MagicMock()
    
    # Since error_count > 0, outcome should be "partial" inside _record_audit
    engine._record_audit(mock_dataset, report, "corr_123", 100.0)
    
    saved_event = engine._audit_repo.save.call_args[0][0]
    assert saved_event.outcome == "partial"
    
    # Test outcome "failure" when critical_count > 0
    report.critical_count = 1
    engine._record_audit(mock_dataset, report, "corr_123", 100.0)
    saved_event = engine._audit_repo.save.call_args[0][0]
    assert saved_event.outcome == "failure"
    
    # Test outcome "success" when both are 0
    report.critical_count = 0
    report.error_count = 0
    engine._record_audit(mock_dataset, report, "corr_123", 100.0)
    saved_event = engine._audit_repo.save.call_args[0][0]
    assert saved_event.outcome == "success"

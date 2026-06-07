import pytest
import pandas as pd
import numpy as np

from src.anomaly.detectors.statistical_detectors import (
    ZScoreDetector,
    IQRDetector,
    DistributionDriftDetector,
)
from src.anomaly.detectors.quality_detectors import (
    NullSpikeDetector,
    DuplicateSpikeDetector,
    VolumeAnomalyDetector,
)
from src.common.config import AnomalyConfig
from src.common.models import Severity

# --- ZScoreDetector Tests ---

def test_zscore_detector_empty_df():
    df = pd.DataFrame()
    config = AnomalyConfig(zscore_threshold=2.0)
    detector = ZScoreDetector()
    assert not detector.detect(df, config)

def test_zscore_detector_no_outliers():
    df = pd.DataFrame({"val": [1, 2, 3, 4, 5]})
    config = AnomalyConfig(zscore_threshold=3.0)
    detector = ZScoreDetector()
    assert not detector.detect(df, config)

def test_zscore_detector_high_low_outliers():
    # 100 rows, 1 low outlier, 1 high outlier -> rate is 2% -> ERROR severity
    df = pd.DataFrame({"val": [10]*98 + [-1000, 1000]})
    config = AnomalyConfig(zscore_threshold=3.0)
    detector = ZScoreDetector()
    findings = detector.detect(df, config)
    assert len(findings) == 1
    assert findings[0].severity == Severity.ERROR
    assert findings[0].affected_rows == 2

def test_zscore_detector_severity_levels():
    detector = ZScoreDetector()
    assert detector._severity_from_rate(0.15) == Severity.CRITICAL
    assert detector._severity_from_rate(0.05) == Severity.ERROR
    assert detector._severity_from_rate(0.01) == Severity.WARNING

def test_zscore_detector_fallback_no_scipy(monkeypatch):
    import src.anomaly.detectors.statistical_detectors as stat_det
    monkeypatch.setattr(stat_det, "_HAS_SCIPY", False)
    
    df = pd.DataFrame({"val": [1, 1, 1, 1, 1, 1, 1, 1, 1, 100]})
    config = AnomalyConfig(zscore_threshold=2.0)
    detector = ZScoreDetector()
    findings = detector.detect(df, config)
    assert len(findings) == 1
    assert findings[0].affected_rows == 1

def test_zscore_detector_insufficient_data():
    df = pd.DataFrame({"val": [1]})
    config = AnomalyConfig(zscore_threshold=2.0)
    detector = ZScoreDetector()
    assert not detector.detect(df, config)

def test_zscore_detector_std_zero(monkeypatch):
    import src.anomaly.detectors.statistical_detectors as stat_det
    monkeypatch.setattr(stat_det, "_HAS_SCIPY", False)
    df = pd.DataFrame({"val": [5, 5, 5, 5]})
    config = AnomalyConfig(zscore_threshold=2.0)
    detector = ZScoreDetector()
    assert not detector.detect(df, config)

# --- IQRDetector Tests ---

def test_iqr_detector_empty_df():
    df = pd.DataFrame()
    config = AnomalyConfig(iqr_multiplier=1.5)
    detector = IQRDetector()
    assert not detector.detect(df, config)

def test_iqr_detector_insufficient_data():
    df = pd.DataFrame({"val": [1, 2, 3]})
    config = AnomalyConfig(iqr_multiplier=1.5)
    detector = IQRDetector()
    assert not detector.detect(df, config)

def test_iqr_detector_constant_col():
    df = pd.DataFrame({"val": [5, 5, 5, 5, 5]})
    config = AnomalyConfig(iqr_multiplier=1.5)
    detector = IQRDetector()
    assert not detector.detect(df, config)

def test_iqr_detector_high_low_outliers():
    # Make sure IQR is non-zero
    df = pd.DataFrame({"val": [-100, 10, 11, 12, 13, 14, 15, 16, 17, 100]})
    config = AnomalyConfig(iqr_multiplier=1.5)
    detector = IQRDetector()
    findings = detector.detect(df, config)
    assert len(findings) == 1
    assert findings[0].affected_rows == 2 # -100 and 100 are outside
    # Outlier rate 2/10 = 20% -> CRITICAL
    assert findings[0].severity == Severity.CRITICAL

def test_iqr_detector_severity_levels():
    detector = IQRDetector()
    assert detector._severity_from_rate(0.10) == Severity.CRITICAL
    assert detector._severity_from_rate(0.02) == Severity.ERROR
    assert detector._severity_from_rate(0.01) == Severity.WARNING

# --- DistributionDriftDetector Tests ---

def test_drift_detector_no_expectations():
    df = pd.DataFrame({"val": [1, 2, 3]})
    config = AnomalyConfig() # no model_extra
    detector = DistributionDriftDetector()
    assert not detector.detect(df, config)

def test_drift_detector_empty_df():
    df = pd.DataFrame()
    from unittest.mock import Mock
    config = Mock()
    config.model_extra = {"expected_stats": {"val": {"mean": 1.0}}}
    detector = DistributionDriftDetector()
    assert not detector.detect(df, config)

def test_drift_detector_with_drift():
    # Observed mean = 10, expected = 5 -> change = 100% (CRITICAL->ERROR for drift? Wait, >=50% is ERROR)
    # Observed std = 0, expected = 10 -> change = 100% -> ERROR
    df = pd.DataFrame({"val": [10, 10, 10, 10]})
    from unittest.mock import Mock
    config = Mock()
    config.model_extra = {"expected_stats": {"val": {"mean": 5.0, "std": 10.0}}}
    
    detector = DistributionDriftDetector()
    findings = detector.detect(df, config)
    assert len(findings) == 2
    for f in findings:
        assert f.severity == Severity.ERROR

def test_drift_detector_warning_drift():
    # expected 100, observed 130 -> 30% drift -> WARNING
    df = pd.DataFrame({"val": [130, 130]})
    from unittest.mock import Mock
    config = Mock()
    config.model_extra = {"expected_stats": {"val": {"mean": 100.0}}}
    detector = DistributionDriftDetector()
    findings = detector.detect(df, config)
    assert len(findings) == 1
    assert findings[0].severity == Severity.WARNING

def test_drift_detector_no_drift():
    df = pd.DataFrame({"val": [100, 100]})
    from unittest.mock import Mock
    config = Mock()
    config.model_extra = {"expected_stats": {"val": {"mean": 105.0}}} # ~5% drift
    detector = DistributionDriftDetector()
    assert not detector.detect(df, config)

def test_drift_detector_expected_zero():
    # expected 0, observed 10 -> 100% drift -> ERROR
    df = pd.DataFrame({"val": [10, 10]})
    from unittest.mock import Mock
    config = Mock()
    config.model_extra = {"expected_stats": {"val": {"mean": 0.0}}}
    detector = DistributionDriftDetector()
    findings = detector.detect(df, config)
    assert len(findings) == 1
    assert findings[0].severity == Severity.ERROR

def test_drift_detector_expected_zero_observed_zero():
    df = pd.DataFrame({"val": [0, 0]})
    from unittest.mock import Mock
    config = Mock()
    config.model_extra = {"expected_stats": {"val": {"mean": 0.0}}}
    detector = DistributionDriftDetector()
    assert not detector.detect(df, config)

# --- NullSpikeDetector Tests ---

def test_null_spike_empty_df():
    df = pd.DataFrame()
    config = AnomalyConfig(null_spike_threshold=0.1)
    detector = NullSpikeDetector()
    assert not detector.detect(df, config)

def test_null_spike_critical():
    df = pd.DataFrame({"col": [None]*9 + [1]})
    config = AnomalyConfig(null_spike_threshold=0.1)
    detector = NullSpikeDetector()
    findings = detector.detect(df, config)
    assert len(findings) == 1
    assert findings[0].severity == Severity.CRITICAL

def test_null_spike_error():
    df = pd.DataFrame({"col": [None]*8 + [1, 2]})
    config = AnomalyConfig(null_spike_threshold=0.1)
    detector = NullSpikeDetector()
    findings = detector.detect(df, config)
    assert findings[0].severity == Severity.ERROR

def test_null_spike_warning():
    df = pd.DataFrame({"col": [None]*2 + [1]*8})
    config = AnomalyConfig(null_spike_threshold=0.1)
    detector = NullSpikeDetector()
    findings = detector.detect(df, config)
    assert findings[0].severity == Severity.WARNING

def test_null_spike_below_threshold():
    df = pd.DataFrame({"col": [None]*1 + [1]*9})
    config = AnomalyConfig(null_spike_threshold=0.2)
    detector = NullSpikeDetector()
    assert not detector.detect(df, config)

# --- DuplicateSpikeDetector Tests ---

def test_duplicate_spike_empty_df():
    df = pd.DataFrame()
    config = AnomalyConfig(duplicate_spike_threshold=0.1)
    detector = DuplicateSpikeDetector()
    assert not detector.detect(df, config)

def test_duplicate_spike_critical():
    # 10 rows, 3 unique -> 7 duplicates -> rate 70%
    df = pd.DataFrame({"col": [1, 2, 3] + [1]*7})
    config = AnomalyConfig(duplicate_spike_threshold=0.1)
    detector = DuplicateSpikeDetector()
    findings = detector.detect(df, config)
    assert len(findings) == 1
    assert findings[0].severity == Severity.CRITICAL

def test_duplicate_spike_error():
    # 10 rows, 5 unique -> 5 duplicates -> rate 50%
    df = pd.DataFrame({"col": [1, 2, 3, 4, 5] + [1]*5})
    config = AnomalyConfig(duplicate_spike_threshold=0.1)
    detector = DuplicateSpikeDetector()
    findings = detector.detect(df, config)
    assert findings[0].severity == Severity.ERROR

def test_duplicate_spike_warning():
    # 10 rows, 7 unique -> 3 duplicates -> rate 30%
    df = pd.DataFrame({"col": [1, 2, 3, 4, 5, 6, 7] + [1]*3})
    config = AnomalyConfig(duplicate_spike_threshold=0.1)
    detector = DuplicateSpikeDetector()
    findings = detector.detect(df, config)
    assert findings[0].severity == Severity.WARNING

def test_duplicate_spike_below_threshold():
    df = pd.DataFrame({"col": [1, 2, 3, 4, 5, 6, 7, 8, 9, 1]})
    config = AnomalyConfig(duplicate_spike_threshold=0.2)
    detector = DuplicateSpikeDetector()
    assert not detector.detect(df, config)

# --- VolumeAnomalyDetector Tests ---

def test_volume_anomaly_empty():
    df = pd.DataFrame()
    config = AnomalyConfig()
    detector = VolumeAnomalyDetector()
    findings = detector.detect(df, config)
    assert len(findings) == 1
    assert findings[0].severity == Severity.CRITICAL

def test_volume_anomaly_pass():
    df = pd.DataFrame({"col": [1]})
    config = AnomalyConfig()
    detector = VolumeAnomalyDetector()
    assert not detector.detect(df, config)

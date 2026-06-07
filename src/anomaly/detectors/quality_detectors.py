"""
DataPipeline CLI — Data Quality Anomaly Detectors

Implements:
- NullSpikeDetector      — flags columns exceeding a null-rate threshold.
- DuplicateSpikeDetector — flags when duplicate row rate exceeds a threshold.
- VolumeAnomalyDetector  — flags suspiciously low (< 1 row) datasets.
"""

from __future__ import annotations

import pandas as pd

from src.common.config import AnomalyConfig
from src.common.models import AnomalyCategory, AnomalyFinding, Severity
from src.anomaly.detectors.base_detector import BaseDetector


# ---------------------------------------------------------------------------
# NullSpikeDetector
# ---------------------------------------------------------------------------


class NullSpikeDetector(BaseDetector):
    """Flag columns where the null rate exceeds ``config.null_spike_threshold``.

    For each column, the null rate is computed as::

        null_rate = null_count / total_rows

    A finding is emitted when ``null_rate > null_spike_threshold``.

    Severity:
    - ``CRITICAL``  — null rate ≥ 90 %.
    - ``ERROR``     — null rate ≥ 75 %.
    - ``WARNING``   — null rate above threshold but below 75 %.
    """

    @property
    def detector_name(self) -> str:
        return "null_spike"

    @property
    def category(self) -> AnomalyCategory:
        return AnomalyCategory.QUALITY

    def detect(
        self,
        df: pd.DataFrame,
        config: AnomalyConfig,
    ) -> list[AnomalyFinding]:
        """Detect columns with an abnormally high null rate.

        Args:
            df: Input DataFrame.
            config: Anomaly configuration supplying ``null_spike_threshold``.

        Returns:
            List of :class:`~src.common.models.AnomalyFinding` objects.
        """
        findings: list[AnomalyFinding] = []
        threshold: float = config.null_spike_threshold

        if df.empty:
            return findings

        total_rows = len(df)

        for col in df.columns:
            null_count = int(df[col].isna().sum())
            null_rate = null_count / total_rows

            if null_rate <= threshold:
                continue

            severity = self._null_severity(null_rate)
            findings.append(
                AnomalyFinding(
                    column=col,
                    category=self.category,
                    detector_name=self.detector_name,
                    severity=severity,
                    description=(
                        f"Column '{col}' has a null rate of {null_rate:.2%} "
                        f"({null_count}/{total_rows} rows), exceeding the threshold "
                        f"of {threshold:.2%}."
                    ),
                    metric_value=null_rate,
                    threshold_value=threshold,
                    affected_rows=null_count,
                    recommended_action=(
                        "Investigate upstream data sources for missing values. "
                        "Consider imputation, dropping the column, or contacting the data owner."
                    ),
                )
            )

        return findings

    @staticmethod
    def _null_severity(null_rate: float) -> Severity:
        """Classify null rate into a severity level.

        Args:
            null_rate: Fraction of null values in the column.

        Returns:
            Appropriate :class:`~src.common.models.Severity`.
        """
        if null_rate >= 0.90:
            return Severity.CRITICAL
        if null_rate >= 0.75:
            return Severity.ERROR
        return Severity.WARNING


# ---------------------------------------------------------------------------
# DuplicateSpikeDetector
# ---------------------------------------------------------------------------


class DuplicateSpikeDetector(BaseDetector):
    """Flag datasets where the duplicate row rate exceeds a configured threshold.

    The duplicate rate is computed as::

        duplicate_rate = (total_rows - unique_rows) / total_rows

    A single finding covering the whole dataset is emitted when
    ``duplicate_rate > config.duplicate_spike_threshold``.

    Severity:
    - ``CRITICAL``  — duplicate rate ≥ 70 %.
    - ``ERROR``     — duplicate rate ≥ 50 %.
    - ``WARNING``   — above threshold but below 50 %.
    """

    @property
    def detector_name(self) -> str:
        return "duplicate_spike"

    @property
    def category(self) -> AnomalyCategory:
        return AnomalyCategory.QUALITY

    def detect(
        self,
        df: pd.DataFrame,
        config: AnomalyConfig,
    ) -> list[AnomalyFinding]:
        """Detect an abnormally high duplicate row rate.

        Args:
            df: Input DataFrame.
            config: Anomaly configuration supplying ``duplicate_spike_threshold``.

        Returns:
            List with at most one :class:`~src.common.models.AnomalyFinding`.
        """
        if df.empty:
            return []

        total_rows = len(df)
        unique_rows = len(df.drop_duplicates())
        duplicate_count = total_rows - unique_rows
        duplicate_rate = duplicate_count / total_rows

        threshold: float = config.duplicate_spike_threshold

        if duplicate_rate <= threshold:
            return []

        severity = self._dup_severity(duplicate_rate)
        return [
            AnomalyFinding(
                column="",  # dataset-level finding
                category=self.category,
                detector_name=self.detector_name,
                severity=severity,
                description=(
                    f"Dataset has a duplicate row rate of {duplicate_rate:.2%} "
                    f"({duplicate_count} duplicates / {total_rows} total rows), "
                    f"exceeding the threshold of {threshold:.2%}."
                ),
                metric_value=duplicate_rate,
                threshold_value=threshold,
                affected_rows=duplicate_count,
                recommended_action=(
                    "De-duplicate the dataset using a primary key or hash-based dedup. "
                    "Investigate whether duplicates are intentional (e.g. slowly changing dimensions)."
                ),
            )
        ]

    @staticmethod
    def _dup_severity(rate: float) -> Severity:
        """Classify duplicate rate into a severity level.

        Args:
            rate: Fraction of duplicate rows.

        Returns:
            Appropriate :class:`~src.common.models.Severity`.
        """
        if rate >= 0.70:
            return Severity.CRITICAL
        if rate >= 0.50:
            return Severity.ERROR
        return Severity.WARNING


# ---------------------------------------------------------------------------
# VolumeAnomalyDetector
# ---------------------------------------------------------------------------


class VolumeAnomalyDetector(BaseDetector):
    """Flag datasets with suspiciously low row counts.

    Current logic:
    - If ``row_count < 1`` (empty after ingestion) → CRITICAL finding.

    Future extension: compare against a persisted expected range
    (e.g. from a previous run stored in the database).

    The detector is categorised as :attr:`AnomalyCategory.VOLUME`.
    """

    @property
    def detector_name(self) -> str:
        return "volume_anomaly"

    @property
    def category(self) -> AnomalyCategory:
        return AnomalyCategory.VOLUME

    def detect(
        self,
        df: pd.DataFrame,
        config: AnomalyConfig,
    ) -> list[AnomalyFinding]:
        """Check the row count for volume anomalies.

        Args:
            df: Input DataFrame.
            config: Anomaly configuration (uses ``volume_change_threshold``
                    for future expansion).

        Returns:
            List with at most one :class:`~src.common.models.AnomalyFinding`.
        """
        row_count = len(df)

        if row_count >= 1:
            return []

        return [
            AnomalyFinding(
                column="",
                category=self.category,
                detector_name=self.detector_name,
                severity=Severity.CRITICAL,
                description=(
                    f"Dataset contains {row_count} row(s) — this is below the "
                    "minimum expected volume of 1 row."
                ),
                metric_value=float(row_count),
                threshold_value=1.0,
                affected_rows=0,
                recommended_action=(
                    "Verify the upstream data source is populated. "
                    "An empty dataset usually indicates a pipeline or extraction failure."
                ),
            )
        ]

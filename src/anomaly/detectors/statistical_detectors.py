"""
DataPipeline CLI — Statistical Anomaly Detectors

Implements:
- ZScoreDetector    — flags rows with |z-score| > threshold per numeric column.
- IQRDetector       — flags rows outside the IQR fence per numeric column.
- DistributionDriftDetector — compares column mean/std against expectations.

scipy.stats is used for z-score computation when available; otherwise the
calculation falls back to a pure-pandas implementation.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.common.config import AnomalyConfig
from src.common.models import AnomalyCategory, AnomalyFinding, Severity
from src.anomaly.detectors.base_detector import BaseDetector

# ---------------------------------------------------------------------------
# scipy import (optional)
# ---------------------------------------------------------------------------

try:
    from scipy import stats as _scipy_stats  # type: ignore[import-untyped]
    _HAS_SCIPY = True
except ImportError:
    _HAS_SCIPY = False


# ---------------------------------------------------------------------------
# ZScoreDetector
# ---------------------------------------------------------------------------


class ZScoreDetector(BaseDetector):
    """Flag rows where any numeric column's z-score exceeds the configured threshold.

    For each numeric column, z-scores are computed over the non-null values.
    Rows where ``|z| > config.zscore_threshold`` are counted and reported as
    a single :class:`~src.common.models.AnomalyFinding` per column.

    Severity assignment:
    - ``CRITICAL``  — affected rows ≥ 10 % of total rows.
    - ``ERROR``     — affected rows ≥ 2 % of total rows.
    - ``WARNING``   — any affected rows below 2 %.
    """

    @property
    def detector_name(self) -> str:
        return "zscore"

    @property
    def category(self) -> AnomalyCategory:
        return AnomalyCategory.STATISTICAL

    def detect(
        self,
        df: pd.DataFrame,
        config: AnomalyConfig,
    ) -> list[AnomalyFinding]:
        """Detect z-score outliers in each numeric column.

        Args:
            df: Input DataFrame.
            config: Anomaly configuration supplying ``zscore_threshold``.

        Returns:
            List of :class:`~src.common.models.AnomalyFinding` objects,
            one per column where outliers are found.
        """
        findings: list[AnomalyFinding] = []
        threshold: float = config.zscore_threshold
        numeric_cols = self._numeric_columns(df)

        if df.empty or not numeric_cols:
            return findings

        total_rows = len(df)

        for col in numeric_cols:
            series = df[col].dropna()
            if len(series) < 2:
                continue

            if _HAS_SCIPY:
                z_scores = _scipy_stats.zscore(series, ddof=1)
            else:
                # Pure pandas fallback
                mean = series.mean()
                std = series.std(ddof=1)
                if std == 0:
                    continue
                z_scores = (series - mean) / std

            outlier_mask = z_scores.abs() > threshold
            affected = int(outlier_mask.sum())
            if affected == 0:
                continue

            rate = affected / total_rows
            severity = self._severity_from_rate(rate)

            findings.append(
                AnomalyFinding(
                    column=col,
                    category=self.category,
                    detector_name=self.detector_name,
                    severity=severity,
                    description=(
                        f"Column '{col}': {affected} row(s) have |z-score| > "
                        f"{threshold} (outlier rate: {rate:.2%})."
                    ),
                    metric_value=float(affected),
                    threshold_value=float(threshold),
                    affected_rows=affected,
                    recommended_action=(
                        "Investigate and remove/cap extreme outliers, "
                        "or increase zscore_threshold if values are legitimate."
                    ),
                )
            )

        return findings

    @staticmethod
    def _severity_from_rate(rate: float) -> Severity:
        """Map outlier rate to a Severity level.

        Args:
            rate: Fraction of total rows that are outliers.

        Returns:
            Appropriate :class:`~src.common.models.Severity`.
        """
        if rate >= 0.10:
            return Severity.CRITICAL
        if rate >= 0.02:
            return Severity.ERROR
        return Severity.WARNING


# ---------------------------------------------------------------------------
# IQRDetector
# ---------------------------------------------------------------------------


class IQRDetector(BaseDetector):
    """Flag rows outside the IQR fence for each numeric column.

    Fences:
    - Lower: ``Q1 - multiplier * IQR``
    - Upper: ``Q3 + multiplier * IQR``

    where ``multiplier`` is sourced from ``config.iqr_multiplier``
    (default 1.5, per Tukey's box-plot rule).

    Severity:
    - ``CRITICAL``  — affected rows ≥ 10 % of total rows.
    - ``ERROR``     — affected rows ≥ 2 % of total rows.
    - ``WARNING``   — any affected rows below 2 %.
    """

    @property
    def detector_name(self) -> str:
        return "iqr"

    @property
    def category(self) -> AnomalyCategory:
        return AnomalyCategory.STATISTICAL

    def detect(
        self,
        df: pd.DataFrame,
        config: AnomalyConfig,
    ) -> list[AnomalyFinding]:
        """Detect IQR-based outliers in each numeric column.

        Args:
            df: Input DataFrame.
            config: Anomaly configuration supplying ``iqr_multiplier``.

        Returns:
            List of :class:`~src.common.models.AnomalyFinding` objects.
        """
        findings: list[AnomalyFinding] = []
        multiplier: float = config.iqr_multiplier
        numeric_cols = self._numeric_columns(df)

        if df.empty or not numeric_cols:
            return findings

        total_rows = len(df)

        for col in numeric_cols:
            series = df[col].dropna()
            if len(series) < 4:
                # Need at least 4 points for meaningful quartiles
                continue

            q1: float = float(series.quantile(0.25))
            q3: float = float(series.quantile(0.75))
            iqr: float = q3 - q1

            if iqr == 0:
                continue  # Constant column — IQR not meaningful

            lower_fence = q1 - multiplier * iqr
            upper_fence = q3 + multiplier * iqr

            outlier_mask = (series < lower_fence) | (series > upper_fence)
            affected = int(outlier_mask.sum())
            if affected == 0:
                continue

            rate = affected / total_rows
            severity = self._severity_from_rate(rate)

            findings.append(
                AnomalyFinding(
                    column=col,
                    category=self.category,
                    detector_name=self.detector_name,
                    severity=severity,
                    description=(
                        f"Column '{col}': {affected} row(s) fall outside IQR fence "
                        f"[{lower_fence:.4g}, {upper_fence:.4g}] "
                        f"(outlier rate: {rate:.2%})."
                    ),
                    metric_value=float(affected),
                    threshold_value=float(multiplier),
                    affected_rows=affected,
                    recommended_action=(
                        "Examine values outside the IQR fence. "
                        "Consider capping, removing, or investigating these rows."
                    ),
                )
            )

        return findings

    @staticmethod
    def _severity_from_rate(rate: float) -> Severity:
        """Map outlier rate to a Severity level.

        Args:
            rate: Fraction of total rows that are outliers.

        Returns:
            Appropriate :class:`~src.common.models.Severity`.
        """
        if rate >= 0.10:
            return Severity.CRITICAL
        if rate >= 0.02:
            return Severity.ERROR
        return Severity.WARNING


# ---------------------------------------------------------------------------
# DistributionDriftDetector
# ---------------------------------------------------------------------------


class DistributionDriftDetector(BaseDetector):
    """Detect drift in column mean and standard deviation against expectations.

    Expected statistics are sourced from ``config`` under the optional
    ``expected_stats`` key (a dict of ``{column_name: {mean: float, std: float}}``).
    When no expectations are configured, the detector emits no findings for
    that column (it cannot compare to nothing).

    Drift classification:
    - Change ≥ 50 % vs expected → ``ERROR``.
    - Change ≥ 20 % but < 50 % → ``WARNING``.

    The detector is categorised as :attr:`AnomalyCategory.DISTRIBUTION`.
    """

    @property
    def detector_name(self) -> str:
        return "distribution_drift"

    @property
    def category(self) -> AnomalyCategory:
        return AnomalyCategory.DISTRIBUTION

    def detect(
        self,
        df: pd.DataFrame,
        config: AnomalyConfig,
    ) -> list[AnomalyFinding]:
        """Detect distribution drift for numeric columns with expectations.

        Args:
            df: Input DataFrame.
            config: Anomaly configuration.  Reads ``expected_stats`` if present
                    as a dict of ``{col: {mean, std}}``.

        Returns:
            List of :class:`~src.common.models.AnomalyFinding` objects.
        """
        findings: list[AnomalyFinding] = []
        numeric_cols = self._numeric_columns(df)

        if df.empty or not numeric_cols:
            return findings

        # Retrieve expected stats from config if available.
        # AppConfig stores arbitrary extra keys in the config; we defensively
        # read from the raw extra dict as the AnomalyConfig model doesn't
        # have a typed field for per-column expectations.
        expected_stats: dict[str, Any] = {}
        if hasattr(config, "model_extra") and config.model_extra:
            expected_stats = config.model_extra.get("expected_stats", {})

        for col in numeric_cols:
            col_expected = expected_stats.get(col)
            if not col_expected:
                continue

            series = df[col].dropna()
            if series.empty:
                continue

            observed_mean = float(series.mean())
            observed_std = float(series.std(ddof=1))

            col_findings = []
            col_findings.extend(
                self._check_stat(col, "mean", observed_mean, col_expected)
            )
            col_findings.extend(
                self._check_stat(col, "std", observed_std, col_expected)
            )
            findings.extend(col_findings)

        return findings

    def _check_stat(
        self,
        col: str,
        stat_name: str,
        observed: float,
        expected: dict[str, Any],
    ) -> list[AnomalyFinding]:
        """Compare an observed statistic against its expected value.

        Args:
            col: Column name (for reporting).
            stat_name: Statistic name, e.g. ``'mean'`` or ``'std'``.
            observed: Observed statistic value.
            expected: Dict that may contain the expected value under ``stat_name``.

        Returns:
            A list with at most one :class:`~src.common.models.AnomalyFinding`.
        """
        expected_val = expected.get(stat_name)
        if expected_val is None:
            return []

        exp = float(expected_val)
        if exp == 0:
            if observed == 0:
                return []
            change_rate = 1.0  # treat as 100 % change
        else:
            change_rate = abs(observed - exp) / abs(exp)

        if change_rate < 0.20:
            return []

        severity = Severity.ERROR if change_rate >= 0.50 else Severity.WARNING
        return [
            AnomalyFinding(
                column=col,
                category=self.category,
                detector_name=self.detector_name,
                severity=severity,
                description=(
                    f"Column '{col}' {stat_name} drifted by {change_rate:.1%}: "
                    f"expected={exp:.4g}, observed={observed:.4g}."
                ),
                metric_value=observed,
                threshold_value=exp,
                affected_rows=0,  # distribution-level, not per-row
                recommended_action=(
                    f"Investigate why the {stat_name} of '{col}' has shifted significantly. "
                    "Check for upstream data source changes or schema drift."
                ),
            )
        ]

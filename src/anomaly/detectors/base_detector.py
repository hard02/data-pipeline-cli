"""
DataPipeline CLI — Abstract Base Detector

Defines the contract that every anomaly detection plugin must satisfy.
Detectors are stateless: they receive a DataFrame and an
:class:`~src.common.config.AnomalyConfig` and return a list of
:class:`~src.common.models.AnomalyFinding` objects.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

from src.common.config import AnomalyConfig
from src.common.models import AnomalyCategory, AnomalyFinding


class BaseDetector(ABC):
    """Abstract base class for all anomaly detection plugins.

    Every concrete detector must:
    - Declare a unique ``detector_name`` and its ``category``.
    - Implement ``detect`` to inspect the DataFrame and return findings.

    Design notes:
    - Detectors are **stateless**: all configuration is supplied via the
      :class:`~src.common.config.AnomalyConfig` argument.
    - A detector should **never raise** — instead it should log internally
      or return an empty list when detection is not applicable.
    - Severity should reflect the magnitude of the detected anomaly, not
      just its presence.
    """

    # ------------------------------------------------------------------
    # Abstract properties — subclasses declare as class attributes
    # ------------------------------------------------------------------

    @property
    @abstractmethod
    def detector_name(self) -> str:
        """Unique registry key for this detector (e.g., ``'zscore'``)."""

    @property
    @abstractmethod
    def category(self) -> AnomalyCategory:
        """The :class:`~src.common.models.AnomalyCategory` this detector belongs to."""

    # ------------------------------------------------------------------
    # Core interface
    # ------------------------------------------------------------------

    @abstractmethod
    def detect(
        self,
        df: pd.DataFrame,
        config: AnomalyConfig,
    ) -> list[AnomalyFinding]:
        """Inspect *df* for anomalies and return a list of findings.

        Args:
            df: The DataFrame to inspect.  Must not be mutated.
            config: Anomaly detection configuration sourced from the
                application :class:`~src.common.config.AppConfig`.

        Returns:
            A (possibly empty) list of :class:`~src.common.models.AnomalyFinding`
            objects describing detected anomalies.
        """

    # ------------------------------------------------------------------
    # Helpers available to all subclasses
    # ------------------------------------------------------------------

    def _numeric_columns(self, df: pd.DataFrame) -> list[str]:
        """Return a list of column names with numeric dtypes.

        Args:
            df: DataFrame to inspect.

        Returns:
            Column names whose dtype is numeric.
        """
        return df.select_dtypes(include="number").columns.tolist()

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.detector_name!r}, category={self.category.value!r})"

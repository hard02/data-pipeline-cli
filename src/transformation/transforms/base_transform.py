"""
DataPipeline CLI — Abstract Base Transform

Defines the contract that every transformation plugin must satisfy.
All transforms are stateless, receive their parameters at call-time, and
must produce a valid pandas DataFrame from their input.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import pandas as pd

from src.common.exceptions import TransformationError
from src.observability.logger import PipelineLogger


class BaseTransform(ABC):
    """Abstract base class for all data transformation plugins.

    Every concrete transform must:
    - Declare a unique ``transform_name`` and human-readable ``description``.
    - Implement ``apply`` to perform the transformation in-place or by copy.
    - Optionally override ``validate_params`` to enforce param requirements
      before ``apply`` is called.

    Design notes:
    - Transforms are **stateless**: all configuration is passed via ``params``.
    - Transforms must **not** modify the caller's original DataFrame unless
      explicitly documented (prefer returning a modified copy).
    - Errors during parameter validation raise :exc:`TransformationError`;
      errors during apply should also raise :exc:`TransformationError`.
    """

    # ------------------------------------------------------------------
    # Abstract properties — subclasses declare these as class attributes
    # or properties
    # ------------------------------------------------------------------

    @property
    @abstractmethod
    def transform_name(self) -> str:
        """Unique registry key for this transform (e.g., ``'rename_column'``)."""

    @property
    @abstractmethod
    def description(self) -> str:
        """Short human-readable description shown in ``--list`` output."""

    # ------------------------------------------------------------------
    # Core interface
    # ------------------------------------------------------------------

    @abstractmethod
    def apply(
        self,
        df: pd.DataFrame,
        params: dict[str, Any],
        logger: PipelineLogger,
    ) -> pd.DataFrame:
        """Apply the transformation to *df* and return the result.

        Args:
            df: Input DataFrame. Implementations should treat this as
                read-only and return a new or modified copy.
            params: Transform-specific parameter dictionary sourced from
                the pipeline configuration step entry.
            logger: Bound :class:`~src.observability.logger.PipelineLogger`
                for emitting structured log events.

        Returns:
            Transformed DataFrame.

        Raises:
            TransformationError: If the transformation cannot be applied due
                to incompatible data or invalid parameters.
        """

    # ------------------------------------------------------------------
    # Param validation — override to add checks
    # ------------------------------------------------------------------

    def validate_params(self, params: dict[str, Any]) -> None:
        """Validate the parameter dictionary before ``apply`` is called.

        The default implementation is a no-op.  Subclasses should override
        this method and raise :exc:`TransformationError` for any missing or
        invalid parameter.

        Args:
            params: Parameter dictionary to validate.

        Raises:
            TransformationError: If ``params`` is missing required keys or
                contains invalid values.
        """

    # ------------------------------------------------------------------
    # Helpers available to all subclasses
    # ------------------------------------------------------------------

    def _require_param(
        self,
        params: dict[str, Any],
        key: str,
        *,
        expected_type: type | None = None,
    ) -> Any:
        """Assert that ``key`` exists in ``params`` (and optionally check type).

        Args:
            params: The parameter dictionary to inspect.
            key: The required parameter name.
            expected_type: If provided, validate the value's type.

        Returns:
            The parameter value.

        Raises:
            TransformationError: If the key is missing or the type doesn't match.
        """
        if key not in params:
            raise TransformationError(
                f"Transform '{self.transform_name}' requires parameter '{key}'.",
                transform_name=self.transform_name,
                remediation=f"Add '{key}' to the step params in your pipeline config.",
            )
        val = params[key]
        if expected_type is not None and not isinstance(val, expected_type):
            raise TransformationError(
                f"Transform '{self.transform_name}': param '{key}' must be "
                f"{expected_type.__name__}, got {type(val).__name__}.",
                transform_name=self.transform_name,
            )
        return val

    def _assert_column_exists(self, df: pd.DataFrame, column: str) -> None:
        """Raise :exc:`TransformationError` if ``column`` is not in ``df``.

        Args:
            df: DataFrame to inspect.
            column: Expected column name.

        Raises:
            TransformationError: If the column is absent.
        """
        if column not in df.columns:
            raise TransformationError(
                f"Transform '{self.transform_name}': column '{column}' not found in DataFrame. "
                f"Available columns: {list(df.columns)}",
                transform_name=self.transform_name,
                remediation="Check column name spelling and ensure prior transforms haven't removed it.",
            )

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.transform_name!r})"

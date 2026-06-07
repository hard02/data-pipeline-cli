"""
DataPipeline CLI — Value-Level Transformations

Transforms that operate on the content of rows or cells:
string standardisation, row filtering, and null-value filling.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.common.exceptions import TransformationError
from src.observability.logger import PipelineLogger
from src.transformation.transforms.base_transform import BaseTransform

# ---------------------------------------------------------------------------
# Operator map for FilterRowsTransform
# ---------------------------------------------------------------------------

_OPERATOR_LABELS = frozenset(
    {"eq", "ne", "gt", "lt", "gte", "lte", "contains", "isnull", "notnull"}
)

_FILL_STRATEGIES = frozenset(
    {"value", "mean", "median", "mode", "forward_fill", "backward_fill"}
)

_STRING_MODES = frozenset({"lower", "upper", "title"})


# ---------------------------------------------------------------------------
# StandardizeTransform
# ---------------------------------------------------------------------------


class StandardizeTransform(BaseTransform):
    """Normalise string values in a column to a consistent case.

    Params:
        ``column`` (str):  Target column name.
        ``mode``   (str):  One of ``lower``, ``upper``, or ``title``.

    Example config step::

        - transform: standardize
          params:
            column: country
            mode: upper
    """

    @property
    def transform_name(self) -> str:
        return "standardize"

    @property
    def description(self) -> str:
        return "Normalise a string column to lowercase, uppercase, or title-case."

    def validate_params(self, params: dict[str, Any]) -> None:
        """Validate ``column`` and ``mode`` parameters.

        Args:
            params: Step parameter dictionary.

        Raises:
            TransformationError: If required keys are missing or mode is invalid.
        """
        self._require_param(params, "column", expected_type=str)
        self._require_param(params, "mode", expected_type=str)
        mode = params["mode"].lower()
        if mode not in _STRING_MODES:
            raise TransformationError(
                f"standardize: 'mode' must be one of {sorted(_STRING_MODES)}, "
                f"got '{params['mode']}'.",
                transform_name=self.transform_name,
                remediation="Set mode to 'lower', 'upper', or 'title'.",
            )

    def apply(
        self,
        df: pd.DataFrame,
        params: dict[str, Any],
        logger: PipelineLogger,
    ) -> pd.DataFrame:
        """Apply case normalisation to the target column.

        Non-string (NaN / numeric) values are left unchanged.

        Args:
            df: Input DataFrame.
            params: Must contain ``column`` and ``mode`` keys.
            logger: Structured logger.

        Returns:
            DataFrame with the column standardised.

        Raises:
            TransformationError: If the column does not exist or mode is invalid.
        """
        self.validate_params(params)
        column: str = params["column"]
        mode: str = params["mode"].lower()
        self._assert_column_exists(df, column)

        result = df.copy()
        series = result[column]

        mode_ops: dict[str, Any] = {
            "lower": series.str.lower(),
            "upper": series.str.upper(),
            "title": series.str.title(),
        }

        result[column] = mode_ops[mode]
        logger.info(
            "Standardized column",
            transform=self.transform_name,
            column=column,
            mode=mode,
        )
        return result


# ---------------------------------------------------------------------------
# FilterRowsTransform
# ---------------------------------------------------------------------------


class FilterRowsTransform(BaseTransform):
    """Filter (keep) rows from the DataFrame based on a column condition.

    Supported operators:
    - ``eq``      — equal to value
    - ``ne``      — not equal to value
    - ``gt``      — greater than value
    - ``lt``      — less than value
    - ``gte``     — greater than or equal to value
    - ``lte``     — less than or equal to value
    - ``contains``— string contains value (case-sensitive)
    - ``isnull``  — value is null/NaN (``value`` param ignored)
    - ``notnull`` — value is not null/NaN (``value`` param ignored)

    Params:
        ``column``   (str): Column to apply the condition on.
        ``operator`` (str): One of the supported operators above.
        ``value``    (Any): Comparison operand (not used for ``isnull`` / ``notnull``).

    Example config step::

        - transform: filter_rows
          params:
            column: status
            operator: eq
            value: active
    """

    @property
    def transform_name(self) -> str:
        return "filter_rows"

    @property
    def description(self) -> str:
        return "Keep rows where a column satisfies a comparison condition."

    def validate_params(self, params: dict[str, Any]) -> None:
        """Validate ``column`` and ``operator`` parameters.

        Args:
            params: Step parameter dictionary.

        Raises:
            TransformationError: If required keys are missing or operator is invalid.
        """
        self._require_param(params, "column", expected_type=str)
        self._require_param(params, "operator", expected_type=str)
        op = params["operator"]
        if op not in _OPERATOR_LABELS:
            raise TransformationError(
                f"filter_rows: unsupported operator '{op}'. "
                f"Supported: {sorted(_OPERATOR_LABELS)}",
                transform_name=self.transform_name,
                remediation="Choose one of the supported comparison operators.",
            )
        # Value is required for non-null operators
        if op not in ("isnull", "notnull") and "value" not in params:
            raise TransformationError(
                f"filter_rows: 'value' parameter is required for operator '{op}'.",
                transform_name=self.transform_name,
                remediation="Add a 'value' key to the step params.",
            )

    def apply(
        self,
        df: pd.DataFrame,
        params: dict[str, Any],
        logger: PipelineLogger,
    ) -> pd.DataFrame:
        """Apply the row filter and return the kept rows.

        Args:
            df: Input DataFrame.
            params: Must contain ``column`` and ``operator``; optionally ``value``.
            logger: Structured logger.

        Returns:
            Filtered DataFrame (rows satisfying the condition are kept).

        Raises:
            TransformationError: If the column is missing or the filter expression
                cannot be evaluated.
        """
        self.validate_params(params)
        column: str = params["column"]
        op: str = params["operator"]
        value: Any = params.get("value")
        self._assert_column_exists(df, column)

        series = df[column]

        try:
            if op == "eq":
                mask = series == value
            elif op == "ne":
                mask = series != value
            elif op == "gt":
                mask = series > value  # type: ignore[operator]
            elif op == "lt":
                mask = series < value  # type: ignore[operator]
            elif op == "gte":
                mask = series >= value  # type: ignore[operator]
            elif op == "lte":
                mask = series <= value  # type: ignore[operator]
            elif op == "contains":
                mask = series.str.contains(str(value), na=False)
            elif op == "isnull":
                mask = series.isna()
            elif op == "notnull":
                mask = series.notna()
            else:
                # Should never reach here after validate_params
                raise TransformationError(
                    f"filter_rows: unknown operator '{op}'.",
                    transform_name=self.transform_name,
                )
        except (TypeError, ValueError) as exc:
            raise TransformationError(
                f"filter_rows: error applying operator '{op}' on column '{column}': {exc}",
                transform_name=self.transform_name,
                details=str(exc),
            ) from exc

        before_rows = len(df)
        result = df[mask].reset_index(drop=True)
        after_rows = len(result)

        logger.info(
            "Filtered rows",
            transform=self.transform_name,
            column=column,
            operator=op,
            before_rows=before_rows,
            after_rows=after_rows,
            dropped_rows=before_rows - after_rows,
        )
        return result


# ---------------------------------------------------------------------------
# FillNullTransform
# ---------------------------------------------------------------------------


class FillNullTransform(BaseTransform):
    """Fill null values in a column using a specified strategy or literal value.

    Supported strategies:
    - ``value``         — fill with a literal value from the ``value`` param.
    - ``mean``          — fill with the column mean (numeric only).
    - ``median``        — fill with the column median (numeric only).
    - ``mode``          — fill with the column mode (most frequent value).
    - ``forward_fill``  — propagate the last valid observation forward.
    - ``backward_fill`` — propagate the next valid observation backward.

    Params:
        ``column``   (str): Target column name.
        ``strategy`` (str): One of the supported strategies above.
        ``value``    (Any, optional): Literal fill value when ``strategy='value'``.

    Example config step::

        - transform: fill_null
          params:
            column: discount
            strategy: mean
    """

    @property
    def transform_name(self) -> str:
        return "fill_null"

    @property
    def description(self) -> str:
        return "Fill null values in a column with a literal or computed value."

    def validate_params(self, params: dict[str, Any]) -> None:
        """Validate ``column`` and ``strategy`` parameters.

        Args:
            params: Step parameter dictionary.

        Raises:
            TransformationError: If required keys are missing or strategy is invalid.
        """
        self._require_param(params, "column", expected_type=str)
        self._require_param(params, "strategy", expected_type=str)
        strategy = params["strategy"]
        if strategy not in _FILL_STRATEGIES:
            raise TransformationError(
                f"fill_null: unsupported strategy '{strategy}'. "
                f"Supported: {sorted(_FILL_STRATEGIES)}",
                transform_name=self.transform_name,
                remediation="Choose one of: value, mean, median, mode, forward_fill, backward_fill.",
            )
        if strategy == "value" and "value" not in params:
            raise TransformationError(
                "fill_null: 'value' parameter is required when strategy='value'.",
                transform_name=self.transform_name,
                remediation="Add a 'value' key to the step params.",
            )

    def apply(
        self,
        df: pd.DataFrame,
        params: dict[str, Any],
        logger: PipelineLogger,
    ) -> pd.DataFrame:
        """Fill null values according to the configured strategy.

        Args:
            df: Input DataFrame.
            params: Must contain ``column`` and ``strategy`` keys.
            logger: Structured logger.

        Returns:
            DataFrame with nulls in the target column filled.

        Raises:
            TransformationError: If the column is missing, the strategy is
                inapplicable (e.g., mean on a non-numeric column), or
                the computation fails.
        """
        self.validate_params(params)
        column: str = params["column"]
        strategy: str = params["strategy"]
        self._assert_column_exists(df, column)

        result = df.copy()
        series = result[column]
        null_count_before = int(series.isna().sum())

        try:
            if strategy == "value":
                fill_val: Any = params["value"]
                result[column] = series.fillna(fill_val)

            elif strategy == "mean":
                mean_val = series.mean()
                result[column] = series.fillna(mean_val)

            elif strategy == "median":
                median_val = series.median()
                result[column] = series.fillna(median_val)

            elif strategy == "mode":
                mode_series = series.mode()
                if mode_series.empty:
                    logger.warning(
                        "fill_null: mode is undefined (all nulls?), no fill applied.",
                        transform=self.transform_name,
                        column=column,
                    )
                else:
                    result[column] = series.fillna(mode_series.iloc[0])

            elif strategy == "forward_fill":
                result[column] = series.ffill()

            elif strategy == "backward_fill":
                result[column] = series.bfill()

        except (TypeError, ValueError) as exc:
            raise TransformationError(
                f"fill_null: strategy '{strategy}' failed on column '{column}': {exc}",
                transform_name=self.transform_name,
                remediation=(
                    "Ensure the column dtype is compatible with the chosen strategy. "
                    "mean/median require numeric columns."
                ),
                details=str(exc),
            ) from exc

        null_count_after = int(result[column].isna().sum())
        logger.info(
            "Filled null values",
            transform=self.transform_name,
            column=column,
            strategy=strategy,
            nulls_before=null_count_before,
            nulls_after=null_count_after,
            nulls_filled=null_count_before - null_count_after,
        )
        return result

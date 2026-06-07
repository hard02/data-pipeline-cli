"""
DataPipeline CLI — Column-Level Transformations

Transforms that operate on the structure or schema of the DataFrame:
renaming, dropping, type-converting, and deriving new columns.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.common.exceptions import TransformationError
from src.observability.logger import PipelineLogger
from src.transformation.transforms.base_transform import BaseTransform

# ---------------------------------------------------------------------------
# Type mapping helpers
# ---------------------------------------------------------------------------

_PANDAS_TYPE_MAP: dict[str, str] = {
    # canonical names
    "string": "object",
    "str": "object",
    "text": "object",
    "integer": "int64",
    "int": "int64",
    "int32": "int32",
    "int64": "int64",
    "float": "float64",
    "float32": "float32",
    "float64": "float64",
    "boolean": "bool",
    "bool": "bool",
    "datetime": "datetime64[ns]",
    "date": "datetime64[ns]",
    "timestamp": "datetime64[ns]",
}


def _resolve_dtype(target_type: str) -> str:
    """Map a human-readable type name to a pandas dtype string.

    Args:
        target_type: Canonical or pandas dtype name.

    Returns:
        Pandas-compatible dtype string.

    Raises:
        TransformationError: If the type is not recognised.
    """
    lower = target_type.lower().strip()
    resolved = _PANDAS_TYPE_MAP.get(lower, lower)  # fall through for raw pandas dtypes
    return resolved


# ---------------------------------------------------------------------------
# RenameColumnTransform
# ---------------------------------------------------------------------------


class RenameColumnTransform(BaseTransform):
    """Rename a single column from one name to another.

    Params:
        ``from`` (str): Current column name.
        ``to``   (str): New column name.

    Example config step::

        - transform: rename_column
          params:
            from: customer_id
            to: cust_id
    """

    @property
    def transform_name(self) -> str:
        return "rename_column"

    @property
    def description(self) -> str:
        return "Rename a column from one name to another."

    def validate_params(self, params: dict[str, Any]) -> None:
        """Validate that ``from`` and ``to`` keys are present and non-empty strings.

        Args:
            params: Step parameter dictionary.

        Raises:
            TransformationError: If required keys are missing or invalid.
        """
        self._require_param(params, "from", expected_type=str)
        self._require_param(params, "to", expected_type=str)
        if not params["from"].strip():
            raise TransformationError(
                "rename_column: 'from' must be a non-empty string.",
                transform_name=self.transform_name,
            )
        if not params["to"].strip():
            raise TransformationError(
                "rename_column: 'to' must be a non-empty string.",
                transform_name=self.transform_name,
            )

    def apply(
        self,
        df: pd.DataFrame,
        params: dict[str, Any],
        logger: PipelineLogger,
    ) -> pd.DataFrame:
        """Rename column ``params['from']`` to ``params['to']``.

        Args:
            df: Input DataFrame.
            params: Must contain ``from`` and ``to`` string keys.
            logger: Structured logger.

        Returns:
            DataFrame with the column renamed.

        Raises:
            TransformationError: If the source column does not exist.
        """
        self.validate_params(params)
        src: str = params["from"]
        dst: str = params["to"]
        self._assert_column_exists(df, src)

        result = df.rename(columns={src: dst})
        logger.info(
            "Renamed column",
            transform=self.transform_name,
            src_column=src,
            dst_column=dst,
        )
        return result


# ---------------------------------------------------------------------------
# DropColumnTransform
# ---------------------------------------------------------------------------


class DropColumnTransform(BaseTransform):
    """Drop one or more columns from the DataFrame.

    Params:
        ``columns`` (list[str]): Column names to drop.

    Example config step::

        - transform: drop_columns
          params:
            columns:
              - temp_field
              - debug_flag
    """

    @property
    def transform_name(self) -> str:
        return "drop_columns"

    @property
    def description(self) -> str:
        return "Drop one or more columns from the DataFrame."

    def validate_params(self, params: dict[str, Any]) -> None:
        """Validate that ``columns`` is a non-empty list of strings.

        Args:
            params: Step parameter dictionary.

        Raises:
            TransformationError: If the key is missing or the value is invalid.
        """
        self._require_param(params, "columns", expected_type=list)
        if not params["columns"]:
            raise TransformationError(
                "drop_columns: 'columns' list must not be empty.",
                transform_name=self.transform_name,
            )
        for item in params["columns"]:
            if not isinstance(item, str):
                raise TransformationError(
                    f"drop_columns: all entries in 'columns' must be strings, got {type(item).__name__}.",
                    transform_name=self.transform_name,
                )

    def apply(
        self,
        df: pd.DataFrame,
        params: dict[str, Any],
        logger: PipelineLogger,
    ) -> pd.DataFrame:
        """Drop the specified columns.

        Columns that don't exist in the DataFrame are logged as warnings
        and silently skipped (to allow idempotent pipelines).

        Args:
            df: Input DataFrame.
            params: Must contain ``columns`` key with a list of column names.
            logger: Structured logger.

        Returns:
            DataFrame with the specified columns removed.
        """
        self.validate_params(params)
        to_drop: list[str] = params["columns"]

        missing = [c for c in to_drop if c not in df.columns]
        if missing:
            logger.warning(
                "drop_columns: some columns not found, skipping",
                transform=self.transform_name,
                missing_columns=missing,
            )

        valid = [c for c in to_drop if c in df.columns]
        result = df.drop(columns=valid)
        logger.info(
            "Dropped columns",
            transform=self.transform_name,
            dropped=valid,
            skipped=missing,
        )
        return result


# ---------------------------------------------------------------------------
# TypeConversionTransform
# ---------------------------------------------------------------------------


class TypeConversionTransform(BaseTransform):
    """Convert a column to a specified data type.

    Params:
        ``column``      (str): Target column name.
        ``target_type`` (str): Destination dtype (e.g., ``int64``, ``float64``,
                               ``string``, ``datetime``).
        ``errors``      (str, optional): ``'raise'`` (default) or ``'coerce'``.

    Example config step::

        - transform: type_conversion
          params:
            column: age
            target_type: integer
            errors: coerce
    """

    @property
    def transform_name(self) -> str:
        return "type_conversion"

    @property
    def description(self) -> str:
        return "Convert a column's dtype to the specified type."

    def validate_params(self, params: dict[str, Any]) -> None:
        """Validate ``column`` and ``target_type`` parameters.

        Args:
            params: Step parameter dictionary.

        Raises:
            TransformationError: If required keys are missing or invalid.
        """
        self._require_param(params, "column", expected_type=str)
        self._require_param(params, "target_type", expected_type=str)

    def apply(
        self,
        df: pd.DataFrame,
        params: dict[str, Any],
        logger: PipelineLogger,
    ) -> pd.DataFrame:
        """Cast the target column to the requested dtype.

        For datetime targets, ``pd.to_datetime`` is used with the configured
        error strategy.  For numeric types, ``pd.to_numeric`` is used.
        All other types use ``Series.astype``.

        Args:
            df: Input DataFrame.
            params: Must contain ``column`` and ``target_type`` keys.
            logger: Structured logger.

        Returns:
            DataFrame with the column cast to the new type.

        Raises:
            TransformationError: If the column is missing or conversion fails.
        """
        self.validate_params(params)
        column: str = params["column"]
        target_type: str = params["target_type"]
        errors: str = params.get("errors", "raise")

        self._assert_column_exists(df, column)
        resolved = _resolve_dtype(target_type)

        result = df.copy()
        try:
            if resolved in ("datetime64[ns]",):
                result[column] = pd.to_datetime(result[column], errors=errors)  # type: ignore[arg-type]
            elif resolved in ("int64", "int32", "float64", "float32"):
                result[column] = pd.to_numeric(result[column], errors=errors)  # type: ignore[arg-type]
                if resolved in ("int64", "int32") and errors == "coerce":
                    # to_numeric returns float when coercing, re-cast
                    result[column] = result[column].astype(resolved)  # type: ignore[call-overload]
                elif resolved in ("int64", "int32"):
                    result[column] = result[column].astype(resolved)  # type: ignore[call-overload]
            elif resolved == "bool":
                result[column] = result[column].astype(bool)
            else:
                result[column] = result[column].astype(resolved)  # type: ignore[call-overload]
        except (ValueError, TypeError, OverflowError) as exc:
            raise TransformationError(
                f"type_conversion: cannot convert column '{column}' to '{target_type}': {exc}",
                transform_name=self.transform_name,
                remediation=(
                    "Set errors='coerce' to replace unconvertible values with NaN, "
                    "or clean the data before this step."
                ),
                details=str(exc),
            ) from exc

        logger.info(
            "Converted column type",
            transform=self.transform_name,
            column=column,
            target_type=target_type,
            resolved_dtype=resolved,
        )
        return result


# ---------------------------------------------------------------------------
# DerivedFieldTransform
# ---------------------------------------------------------------------------


class DerivedFieldTransform(BaseTransform):
    """Create a new column from a pandas eval() expression.

    Params:
        ``name``       (str): Name of the new column to create.
        ``expression`` (str): A pandas-compatible expression string.
                              Column names in the expression must exist.

    Example config step::

        - transform: derived_field
          params:
            name: revenue_per_unit
            expression: revenue / units

    .. warning::
        The expression is evaluated with ``df.eval()``.  Do **not** pass
        user-controlled strings as expressions in production environments
        without additional sandboxing.
    """

    @property
    def transform_name(self) -> str:
        return "derived_field"

    @property
    def description(self) -> str:
        return "Create a new column from a pandas eval() expression."

    def validate_params(self, params: dict[str, Any]) -> None:
        """Validate that ``name`` and ``expression`` are present.

        Args:
            params: Step parameter dictionary.

        Raises:
            TransformationError: If required keys are missing or invalid.
        """
        self._require_param(params, "name", expected_type=str)
        self._require_param(params, "expression", expected_type=str)
        if not params["name"].strip():
            raise TransformationError(
                "derived_field: 'name' must be a non-empty string.",
                transform_name=self.transform_name,
            )
        if not params["expression"].strip():
            raise TransformationError(
                "derived_field: 'expression' must be a non-empty string.",
                transform_name=self.transform_name,
            )

    def apply(
        self,
        df: pd.DataFrame,
        params: dict[str, Any],
        logger: PipelineLogger,
    ) -> pd.DataFrame:
        """Evaluate the expression and assign the result to a new column.

        The expression is evaluated via ``df.eval(expression)`` using the
        ``local_dict={}`` guard to prevent access to local Python scope.

        Args:
            df: Input DataFrame.
            params: Must contain ``name`` and ``expression`` keys.
            logger: Structured logger.

        Returns:
            DataFrame with the new derived column appended.

        Raises:
            TransformationError: If the expression is invalid or references
                missing columns.
        """
        self.validate_params(params)
        name: str = params["name"]
        expression: str = params["expression"]

        result = df.copy()
        try:
            result[name] = result.eval(expression, local_dict={})
        except Exception as exc:
            raise TransformationError(
                f"derived_field: expression evaluation failed for '{expression}': {exc}",
                transform_name=self.transform_name,
                remediation=(
                    "Ensure column names in the expression exist and the expression "
                    "uses valid pandas arithmetic/comparison operators."
                ),
                details=str(exc),
            ) from exc

        logger.info(
            "Created derived column",
            transform=self.transform_name,
            new_column=name,
            expression=expression,
        )
        return result

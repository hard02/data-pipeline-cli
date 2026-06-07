"""
DataPipeline CLI — Schema Validation Rules

Rules that validate structural correctness of a DataFrame against a
SchemaDefinition: column presence, data-type conformance, and column order.
"""

from __future__ import annotations

import time

import pandas as pd

from src.common.constants import DTYPE_TO_PANDAS, MAX_SAMPLE_FAILURES
from src.common.models import RuleResult, RuleType, SchemaDefinition, Severity
from src.validation.rules.base_rule import BaseValidationRule


# ---------------------------------------------------------------------------
# RequiredColumnsRule
# ---------------------------------------------------------------------------


class RequiredColumnsRule(BaseValidationRule):
    """Verify that every non-nullable column defined in the schema is present
    in the DataFrame.

    **Config keys** (optional, read from the ``config`` argument):
        - ``extra_required_columns`` (list[str]): Additional column names to
          require beyond those flagged as non-nullable in the schema.

    Severity: ERROR — missing required columns are always a blocking failure.
    """

    @property
    def rule_name(self) -> str:
        return "required_columns"

    @property
    def rule_type(self) -> RuleType:
        return RuleType.SCHEMA

    @property
    def severity(self) -> Severity:
        return Severity.ERROR

    def validate(
        self,
        df: pd.DataFrame,
        schema: SchemaDefinition,
        config: dict,
    ) -> RuleResult:
        """Check that all non-nullable schema columns exist in the DataFrame.

        Args:
            df: Dataset to validate.
            schema: Schema definition with column metadata.
            config: Rule-level config; supports ``extra_required_columns``.

        Returns:
            RuleResult indicating pass/fail with missing column names listed.
        """
        start = time.perf_counter()

        required = set(schema.required_columns)
        extra = set(config.get("extra_required_columns", []))
        required |= extra

        df_columns = set(df.columns.tolist())
        missing = sorted(required - df_columns)

        elapsed_ms = (time.perf_counter() - start) * 1000.0

        if not missing:
            return self._make_result(
                passed=True,
                message=(
                    f"All {len(required)} required column(s) are present."
                    if required
                    else "No required columns defined in schema."
                ),
                failed_count=0,
                total_count=len(required),
                duration_ms=elapsed_ms,
            )

        return self._make_result(
            passed=False,
            message=(
                f"{len(missing)} required column(s) missing from dataset: {missing}"
            ),
            failed_count=len(missing),
            total_count=len(required),
            sample_failures=missing[:MAX_SAMPLE_FAILURES],
            duration_ms=elapsed_ms,
        )


# ---------------------------------------------------------------------------
# DataTypeRule
# ---------------------------------------------------------------------------


class DataTypeRule(BaseValidationRule):
    """Verify that each column present in both the schema and the DataFrame
    has a compatible pandas dtype.

    Compatibility is determined via :data:`~src.common.constants.DTYPE_TO_PANDAS`.
    A column with an incompatible type will attempt a cast; if the cast succeeds
    with no data loss (i.e. all non-null values survive), the column is considered
    compatible. Otherwise, a failure is recorded for that column.

    **Config keys** (optional):
        - ``strict`` (bool, default ``False``): When ``True``, skip the
          cast-compatibility check and require an exact dtype match.

    Severity: ERROR.
    """

    @property
    def rule_name(self) -> str:
        return "data_type"

    @property
    def rule_type(self) -> RuleType:
        return RuleType.SCHEMA

    @property
    def severity(self) -> Severity:
        return Severity.ERROR

    def validate(
        self,
        df: pd.DataFrame,
        schema: SchemaDefinition,
        config: dict,
    ) -> RuleResult:
        """Check dtype compatibility for each column defined in the schema.

        Args:
            df: Dataset to validate.
            schema: Schema definition with expected column types.
            config: Rule-level config; supports ``strict``.

        Returns:
            RuleResult with per-column dtype mismatches in sample_failures.
        """
        start = time.perf_counter()
        strict: bool = bool(config.get("strict", False))

        failures: list[str] = []
        checked = 0

        for col_def in schema.columns:
            if col_def.name not in df.columns:
                # Missing columns are handled by RequiredColumnsRule
                continue

            checked += 1
            expected_pandas = DTYPE_TO_PANDAS.get(col_def.dtype, "object")
            actual_dtype = str(df[col_def.name].dtype)

            if _dtypes_compatible(actual_dtype, expected_pandas):
                continue

            if not strict:
                # Attempt cast and check no values are lost
                if _castable(df[col_def.name], expected_pandas):
                    continue

            failures.append(
                f"'{col_def.name}': expected pandas dtype '{expected_pandas}' "
                f"(schema type '{col_def.dtype}'), got '{actual_dtype}'"
            )

        elapsed_ms = (time.perf_counter() - start) * 1000.0

        if not failures:
            return self._make_result(
                passed=True,
                message=f"All {checked} checked column(s) have compatible data types.",
                total_count=checked,
                duration_ms=elapsed_ms,
            )

        return self._make_result(
            passed=False,
            message=f"{len(failures)} column(s) have incompatible data types.",
            failed_count=len(failures),
            total_count=checked,
            sample_failures=failures[:MAX_SAMPLE_FAILURES],
            duration_ms=elapsed_ms,
        )


def _dtypes_compatible(actual: str, expected: str) -> bool:
    """Return True if ``actual`` dtype is compatible with ``expected``."""
    # Numeric coercions
    numeric_families: dict[str, set[str]] = {
        "int64": {"int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64"},
        "float64": {"float16", "float32", "float64"},
        "object": {"object", "string"},
        "bool": {"bool"},
    }
    for canonical, family in numeric_families.items():
        if expected == canonical and actual in family:
            return True
    return actual == expected


def _castable(series: pd.Series, target_dtype: str) -> bool:
    """Return True if the series can be losslessly cast to target_dtype."""
    try:
        non_null = series.dropna()
        if len(non_null) == 0:
            return True
        cast = non_null.astype(target_dtype)
        # Check round-trip for numeric types
        if target_dtype in ("int64", "float64"):
            return cast.notna().all()
        return True
    except (ValueError, TypeError, OverflowError):
        return False


# ---------------------------------------------------------------------------
# ColumnOrderRule
# ---------------------------------------------------------------------------


class ColumnOrderRule(BaseValidationRule):
    """Verify that the DataFrame columns appear in the same order as defined
    in the schema.

    Only columns that appear in **both** the schema and the DataFrame are
    compared. Extra DataFrame columns are ignored.

    **Config keys** (optional):
        - ``ignore_extra_columns`` (bool, default ``True``): Whether columns
          not in the schema are allowed to appear in any position.

    Severity: WARNING — column order mismatches are advisory, not blocking.
    """

    @property
    def rule_name(self) -> str:
        return "column_order"

    @property
    def rule_type(self) -> RuleType:
        return RuleType.SCHEMA

    @property
    def severity(self) -> Severity:
        return Severity.WARNING

    def validate(
        self,
        df: pd.DataFrame,
        schema: SchemaDefinition,
        config: dict,
    ) -> RuleResult:
        """Check that columns present in both schema and DataFrame maintain
        the schema-defined order.

        Args:
            df: Dataset to validate.
            schema: Schema definition with ordered column list.
            config: Rule-level config; supports ``ignore_extra_columns``.

        Returns:
            RuleResult (WARNING severity) describing any ordering issues.
        """
        start = time.perf_counter()

        schema_cols = schema.column_names
        df_cols = list(df.columns)

        # Build the ordered list of columns that appear in both
        schema_ordered = [c for c in schema_cols if c in df_cols]
        df_ordered = [c for c in df_cols if c in schema_ordered]

        elapsed_ms = (time.perf_counter() - start) * 1000.0

        if schema_ordered == df_ordered:
            return self._make_result(
                passed=True,
                message=f"Column order matches schema for {len(schema_ordered)} shared column(s).",
                total_count=len(schema_ordered),
                duration_ms=elapsed_ms,
            )

        # Find first position of mismatch
        mismatches: list[str] = []
        for idx, (expected, actual) in enumerate(zip(schema_ordered, df_ordered)):
            if expected != actual:
                mismatches.append(
                    f"Position {idx}: expected '{expected}', found '{actual}'"
                )

        return self._make_result(
            passed=False,
            message=(
                f"Column order differs from schema. "
                f"Expected: {schema_ordered}, Got: {df_ordered}"
            ),
            failed_count=len(mismatches),
            total_count=len(schema_ordered),
            sample_failures=mismatches[:MAX_SAMPLE_FAILURES],
            duration_ms=elapsed_ms,
            severity=self.severity,  # keep as WARNING
        )

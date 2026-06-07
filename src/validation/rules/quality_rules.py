"""
DataPipeline CLI — Quality Validation Rules

Rules that validate the quality dimensions of a DataFrame:
null-checks, uniqueness, pattern conformance, and numeric range limits.
"""

from __future__ import annotations

import re
import time
from typing import Any

import pandas as pd

from src.common.constants import MAX_SAMPLE_FAILURES
from src.common.models import RuleResult, RuleType, SchemaDefinition, Severity
from src.validation.rules.base_rule import BaseValidationRule


# ---------------------------------------------------------------------------
# NotNullRule
# ---------------------------------------------------------------------------


class NotNullRule(BaseValidationRule):
    """Verify that specified columns contain no null (NaN/None) values.

    **Config keys** (at least one must be provided):
        - ``columns`` (list[str]): Explicit list of column names to check.
          When omitted, the rule uses non-nullable columns from the schema.
        - ``threshold`` (float, default ``0.0``): Allowed null fraction
          (0.0 = zero nulls allowed, 0.05 = up to 5 % nulls tolerated).

    Severity: ERROR.
    """

    @property
    def rule_name(self) -> str:
        return "not_null"

    @property
    def rule_type(self) -> RuleType:
        return RuleType.QUALITY

    @property
    def severity(self) -> Severity:
        return Severity.ERROR

    def validate(
        self,
        df: pd.DataFrame,
        schema: SchemaDefinition,
        config: dict,
    ) -> RuleResult:
        """Check for null values in target columns.

        Args:
            df: Dataset to validate.
            schema: Schema definition (used to infer required columns when
                ``columns`` config key is absent).
            config: Rule-level config; supports ``columns`` and ``threshold``.

        Returns:
            RuleResult with per-column null counts in sample_failures.
        """
        start = time.perf_counter()

        target_cols: list[str] = config.get("columns") or schema.required_columns
        threshold: float = float(config.get("threshold", 0.0))

        # Only check columns that actually exist in the DataFrame
        existing = [c for c in target_cols if c in df.columns]

        failures: list[str] = []
        total_checked = 0

        for col in existing:
            total_rows = len(df)
            null_count = int(df[col].isna().sum())
            null_frac = null_count / total_rows if total_rows > 0 else 0.0
            total_checked += total_rows

            if null_frac > threshold:
                failures.append(
                    f"'{col}': {null_count}/{total_rows} null values "
                    f"({null_frac:.1%}, threshold={threshold:.1%})"
                )

        elapsed_ms = (time.perf_counter() - start) * 1000.0

        if not failures:
            return self._make_result(
                passed=True,
                message=(
                    f"No null violations in {len(existing)} column(s) "
                    f"(threshold={threshold:.1%})."
                ),
                total_count=total_checked,
                duration_ms=elapsed_ms,
            )

        return self._make_result(
            passed=False,
            message=f"{len(failures)} column(s) exceeded the null threshold ({threshold:.1%}).",
            failed_count=len(failures),
            total_count=total_checked,
            sample_failures=failures[:MAX_SAMPLE_FAILURES],
            duration_ms=elapsed_ms,
        )


# ---------------------------------------------------------------------------
# UniqueRule
# ---------------------------------------------------------------------------


class UniqueRule(BaseValidationRule):
    """Verify that specified columns (or column combinations) contain only
    unique values.

    **Config keys**:
        - ``columns`` (list[str]): Columns to check. When a single column
          is listed, row-level uniqueness for that column is checked. When
          multiple columns are listed, the combination of those columns
          must be unique.
        - ``allow_null_duplicates`` (bool, default ``True``): When ``True``,
          null values do not count as duplicates (matching standard SQL
          UNIQUE semantics).

    Severity: ERROR.
    """

    @property
    def rule_name(self) -> str:
        return "unique"

    @property
    def rule_type(self) -> RuleType:
        return RuleType.QUALITY

    @property
    def severity(self) -> Severity:
        return Severity.ERROR

    def validate(
        self,
        df: pd.DataFrame,
        schema: SchemaDefinition,
        config: dict,
    ) -> RuleResult:
        """Check uniqueness of the specified column(s).

        Args:
            df: Dataset to validate.
            schema: Schema definition (consulted for columns with
                ``unique=True`` when ``columns`` config key is absent).
            config: Rule-level config; supports ``columns`` and
                ``allow_null_duplicates``.

        Returns:
            RuleResult with duplicate value samples in sample_failures.
        """
        start = time.perf_counter()

        # Infer columns from schema when not explicitly configured
        configured_cols: list[str] = config.get("columns") or [
            c.name for c in schema.columns if c.unique and c.name in df.columns
        ]

        allow_null_dups: bool = bool(config.get("allow_null_duplicates", True))
        existing = [c for c in configured_cols if c in df.columns]

        if not existing:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=True,
                message="No unique columns configured or found in schema.",
                total_count=0,
                duration_ms=elapsed_ms,
            )

        failures: list[str] = []
        total = len(df)

        for col in existing:
            series = df[col]
            if allow_null_dups:
                series = series.dropna()

            dup_mask = series.duplicated(keep=False)
            dup_count = int(dup_mask.sum())

            if dup_count > 0:
                samples = series[dup_mask].unique().tolist()
                failures.append(
                    f"'{col}': {dup_count} duplicate value(s). "
                    f"Examples: {samples[:5]}"
                )

        elapsed_ms = (time.perf_counter() - start) * 1000.0

        if not failures:
            return self._make_result(
                passed=True,
                message=f"All {len(existing)} checked column(s) are unique.",
                total_count=total,
                duration_ms=elapsed_ms,
            )

        return self._make_result(
            passed=False,
            message=f"{len(failures)} column(s) have duplicate values.",
            failed_count=len(failures),
            total_count=total,
            sample_failures=failures[:MAX_SAMPLE_FAILURES],
            duration_ms=elapsed_ms,
        )


# ---------------------------------------------------------------------------
# PatternMatchRule
# ---------------------------------------------------------------------------


class PatternMatchRule(BaseValidationRule):
    """Verify that string column values match a specified regular expression.

    **Config keys** (required):
        - ``column`` (str): Name of the column to validate.
        - ``pattern`` (str): Regular expression that valid values must match.

    **Config keys** (optional):
        - ``allow_nulls`` (bool, default ``True``): Skip null values.
        - ``flags`` (int, default ``0``): ``re`` module flags
          (e.g. ``re.IGNORECASE``).

    Severity: ERROR.
    """

    @property
    def rule_name(self) -> str:
        return "pattern_match"

    @property
    def rule_type(self) -> RuleType:
        return RuleType.QUALITY

    @property
    def severity(self) -> Severity:
        return Severity.ERROR

    def validate(
        self,
        df: pd.DataFrame,
        schema: SchemaDefinition,
        config: dict,
    ) -> RuleResult:
        """Check that values in the target column match the configured regex.

        Args:
            df: Dataset to validate.
            schema: Not used directly by this rule.
            config: Rule-level config; requires ``column`` and ``pattern``.

        Returns:
            RuleResult with non-matching value samples in sample_failures.
        """
        start = time.perf_counter()

        column: str = config.get("column", "")
        pattern: str = config.get("pattern", "")
        allow_nulls: bool = bool(config.get("allow_nulls", True))
        flags: int = int(config.get("flags", 0))

        if not column or not pattern:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=False,
                message=(
                    "PatternMatchRule requires 'column' and 'pattern' config keys. "
                    f"Got column={column!r}, pattern={pattern!r}."
                ),
                duration_ms=elapsed_ms,
            )

        if column not in df.columns:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=True,
                message=f"Column '{column}' not found in DataFrame; skipping pattern check.",
                duration_ms=elapsed_ms,
            )

        try:
            compiled = re.compile(pattern, flags)
        except re.error as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=False,
                message=f"Invalid regex pattern '{pattern}': {exc}",
                duration_ms=elapsed_ms,
            )

        series: pd.Series = df[column].astype(str)
        null_mask = df[column].isna()

        if allow_nulls:
            # Only test non-null rows
            test_mask = ~null_mask
        else:
            test_mask = pd.Series([True] * len(df), index=df.index)

        total = int(test_mask.sum())
        match_mask = series[test_mask].str.match(compiled)
        failed_values = series[test_mask][~match_mask].tolist()
        fail_count = len(failed_values)

        elapsed_ms = (time.perf_counter() - start) * 1000.0

        if fail_count == 0:
            return self._make_result(
                passed=True,
                message=(
                    f"All {total} checked value(s) in '{column}' match pattern '{pattern}'."
                ),
                total_count=total,
                duration_ms=elapsed_ms,
            )

        return self._make_result(
            passed=False,
            message=(
                f"{fail_count}/{total} value(s) in '{column}' "
                f"do not match pattern '{pattern}'."
            ),
            failed_count=fail_count,
            total_count=total,
            sample_failures=[str(v) for v in failed_values[:MAX_SAMPLE_FAILURES]],
            duration_ms=elapsed_ms,
        )


# ---------------------------------------------------------------------------
# RangeCheckRule
# ---------------------------------------------------------------------------


class RangeCheckRule(BaseValidationRule):
    """Verify that numeric column values fall within a configured [min, max] range.

    **Config keys** (at least one of ``min`` or ``max`` must be provided):
        - ``column`` (str): Name of the numeric column to check.
        - ``min`` (float | int): Inclusive lower bound. Omit to skip lower check.
        - ``max`` (float | int): Inclusive upper bound. Omit to skip upper check.
        - ``allow_nulls`` (bool, default ``True``): Skip null values.

    Severity: ERROR.
    """

    @property
    def rule_name(self) -> str:
        return "range_check"

    @property
    def rule_type(self) -> RuleType:
        return RuleType.QUALITY

    @property
    def severity(self) -> Severity:
        return Severity.ERROR

    def validate(
        self,
        df: pd.DataFrame,
        schema: SchemaDefinition,
        config: dict,
    ) -> RuleResult:
        """Check that numeric values in the target column are within bounds.

        Args:
            df: Dataset to validate.
            schema: Not used directly by this rule.
            config: Rule-level config; requires ``column`` and at least one
                of ``min`` / ``max``.

        Returns:
            RuleResult with out-of-range value samples in sample_failures.
        """
        start = time.perf_counter()

        column: str = config.get("column", "")
        min_val: float | None = config.get("min")
        max_val: float | None = config.get("max")
        allow_nulls: bool = bool(config.get("allow_nulls", True))

        if not column:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=False,
                message="RangeCheckRule requires 'column' config key.",
                duration_ms=elapsed_ms,
            )

        if column not in df.columns:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=True,
                message=f"Column '{column}' not found; skipping range check.",
                duration_ms=elapsed_ms,
            )

        if min_val is None and max_val is None:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=True,
                message="No min/max bounds configured; skipping range check.",
                duration_ms=elapsed_ms,
            )

        # Attempt numeric coercion
        try:
            numeric_series = pd.to_numeric(df[column], errors="coerce")
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=False,
                message=f"Column '{column}' could not be coerced to numeric: {exc}",
                duration_ms=elapsed_ms,
            )

        if allow_nulls:
            working = numeric_series.dropna()
        else:
            working = numeric_series

        total = len(working)
        out_of_range_mask = pd.Series([False] * total, index=working.index)

        if min_val is not None:
            out_of_range_mask |= working < float(min_val)
        if max_val is not None:
            out_of_range_mask |= working > float(max_val)

        fail_count = int(out_of_range_mask.sum())
        sample_vals = working[out_of_range_mask].tolist()

        elapsed_ms = (time.perf_counter() - start) * 1000.0

        bounds_str = f"[{min_val}, {max_val}]"

        if fail_count == 0:
            return self._make_result(
                passed=True,
                message=f"All {total} value(s) in '{column}' are within range {bounds_str}.",
                total_count=total,
                duration_ms=elapsed_ms,
            )

        return self._make_result(
            passed=False,
            message=(
                f"{fail_count}/{total} value(s) in '{column}' "
                f"are outside the allowed range {bounds_str}."
            ),
            failed_count=fail_count,
            total_count=total,
            sample_failures=[str(v) for v in sample_vals[:MAX_SAMPLE_FAILURES]],
            duration_ms=elapsed_ms,
        )

"""
DataPipeline CLI — Referential Integrity Validation Rules

Rules that validate values in a DataFrame column against an external
reference set, implementing foreign-key style constraints without requiring
a relational database.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pandas as pd

from src.common.constants import MAX_SAMPLE_FAILURES
from src.common.models import RuleResult, RuleType, SchemaDefinition, Severity
from src.validation.rules.base_rule import BaseValidationRule


# ---------------------------------------------------------------------------
# ForeignKeyRule
# ---------------------------------------------------------------------------


class ForeignKeyRule(BaseValidationRule):
    """Verify that every non-null value in a column exists in a reference set.

    The reference set can be specified in two ways (checked in priority order):

    1. **Inline list** — a ``reference_values`` list in the rule config.
    2. **Reference CSV** — a ``reference_csv`` file path + ``reference_column``
       pointing to the column in that file that holds the valid values.

    **Config keys**:
        - ``column`` (str, required): Name of the column to validate.
        - ``reference_values`` (list[Any], optional): Allowed values supplied
          directly in config.
        - ``reference_csv`` (str, optional): Path to a CSV file that holds
          the reference values. Mutually exclusive with ``reference_values``;
          ``reference_values`` takes precedence.
        - ``reference_column`` (str, optional): Column name in the reference
          CSV to extract values from. Defaults to the first column.
        - ``allow_nulls`` (bool, default ``True``): Skip null values in the
          target column (nulls are not treated as FK violations).
        - ``reference_encoding`` (str, default ``"utf-8"``): Encoding for the
          reference CSV file.
        - ``reference_delimiter`` (str, default ``","``): Delimiter for the
          reference CSV file.

    Severity: ERROR.
    """

    @property
    def rule_name(self) -> str:
        return "foreign_key"

    @property
    def rule_type(self) -> RuleType:
        return RuleType.REFERENTIAL

    @property
    def severity(self) -> Severity:
        return Severity.ERROR

    def validate(
        self,
        df: pd.DataFrame,
        schema: SchemaDefinition,
        config: dict,
    ) -> RuleResult:
        """Check that all values in the target column are present in the
        reference set.

        Args:
            df: Dataset to validate.
            schema: Schema definition (not used directly by this rule).
            config: Rule-level config; see class docstring for supported keys.

        Returns:
            RuleResult with violating value samples in sample_failures.
        """
        start = time.perf_counter()

        column: str = config.get("column", "")
        allow_nulls: bool = bool(config.get("allow_nulls", True))

        # ------------------------------------------------------------------
        # Validate config
        # ------------------------------------------------------------------
        if not column:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=False,
                message="ForeignKeyRule requires 'column' config key.",
                duration_ms=elapsed_ms,
            )

        if column not in df.columns:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=True,
                message=f"Column '{column}' not found in DataFrame; skipping FK check.",
                duration_ms=elapsed_ms,
            )

        # ------------------------------------------------------------------
        # Build the reference set
        # ------------------------------------------------------------------
        reference_set: frozenset[Any]
        try:
            reference_set = self._load_reference_set(config)
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=False,
                message=f"Failed to load reference set: {exc}",
                duration_ms=elapsed_ms,
            )

        if not reference_set:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return self._make_result(
                passed=False,
                message=(
                    "Reference set is empty. Provide 'reference_values' or a "
                    "non-empty 'reference_csv'."
                ),
                duration_ms=elapsed_ms,
            )

        # ------------------------------------------------------------------
        # Evaluate
        # ------------------------------------------------------------------
        series: pd.Series = df[column]

        if allow_nulls:
            working = series.dropna()
        else:
            working = series

        total = len(working)
        violation_mask = working.apply(lambda v: v not in reference_set)
        fail_count = int(violation_mask.sum())
        violations = working[violation_mask].unique().tolist()

        elapsed_ms = (time.perf_counter() - start) * 1000.0

        ref_label: str
        ref_csv = config.get("reference_csv")
        ref_vals = config.get("reference_values")
        if ref_vals is not None:
            ref_label = f"inline list ({len(reference_set)} values)"
        elif ref_csv:
            ref_col = config.get("reference_column", "<first column>")
            ref_label = f"'{ref_csv}' column '{ref_col}'"
        else:
            ref_label = "unknown source"

        if fail_count == 0:
            return self._make_result(
                passed=True,
                message=(
                    f"All {total} value(s) in '{column}' are present "
                    f"in reference set ({ref_label})."
                ),
                total_count=total,
                duration_ms=elapsed_ms,
            )

        return self._make_result(
            passed=False,
            message=(
                f"{fail_count}/{total} value(s) in '{column}' are not in "
                f"the reference set ({ref_label})."
            ),
            failed_count=fail_count,
            total_count=total,
            sample_failures=[str(v) for v in violations[:MAX_SAMPLE_FAILURES]],
            duration_ms=elapsed_ms,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _load_reference_set(self, config: dict) -> frozenset[Any]:
        """Resolve the reference set from config.

        Priority: ``reference_values`` > ``reference_csv``.

        Args:
            config: Rule-level config dictionary.

        Returns:
            A frozenset of allowed values.

        Raises:
            FileNotFoundError: If the reference CSV path does not exist.
            ValueError: If the reference CSV column is not found.
            pandas errors: If the CSV cannot be parsed.
        """
        # 1. Inline values take priority
        ref_values: list[Any] | None = config.get("reference_values")
        if ref_values is not None:
            return frozenset(ref_values)

        # 2. Load from CSV
        ref_csv: str | None = config.get("reference_csv")
        if not ref_csv:
            return frozenset()

        csv_path = Path(ref_csv)
        if not csv_path.exists():
            raise FileNotFoundError(
                f"Reference CSV not found: {ref_csv}. "
                "Provide an absolute path or a path relative to the working directory."
            )

        encoding: str = config.get("reference_encoding", "utf-8")
        delimiter: str = config.get("reference_delimiter", ",")

        ref_df = pd.read_csv(
            csv_path,
            encoding=encoding,
            sep=delimiter,
            dtype=str,  # read everything as string to avoid type coercion
        )

        ref_col: str | None = config.get("reference_column")
        if ref_col is None:
            # Default to first column
            ref_col = ref_df.columns[0]
        elif ref_col not in ref_df.columns:
            raise ValueError(
                f"Reference column '{ref_col}' not found in '{ref_csv}'. "
                f"Available columns: {ref_df.columns.tolist()}"
            )

        valid_values = ref_df[ref_col].dropna().unique().tolist()
        return frozenset(valid_values)

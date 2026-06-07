"""
DataPipeline CLI — Validation Engine

Orchestrates schema loading, parallel rule execution, quality score
computation, result persistence, and audit event emission for a single
dataset validation run.
"""

from __future__ import annotations

import time
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import pandas as pd

from src.common.config import AppConfig, load_schema_config
from src.common.constants import (
    AUDIT_OUTCOME_FAILURE,
    AUDIT_OUTCOME_SUCCESS,
    DEFAULT_SCHEMA_DIR,
    MAX_SAMPLE_FAILURES,
    QUALITY_WEIGHT_COMPLETENESS,
    QUALITY_WEIGHT_CONSISTENCY,
    QUALITY_WEIGHT_UNIQUENESS,
    QUALITY_WEIGHT_VALIDITY,
)
from src.common.exceptions import SchemaNotFoundError
from src.common.models import (
    AuditEvent,
    ColumnConstraint,
    ColumnDefinition,
    Dataset,
    PipelineStage,
    QualityScore,
    RuleResult,
    RuleType,
    SchemaDefinition,
    Severity,
    ValidationReport,
)
from src.common.utils import duration_ms, generate_id, hash_string, utc_now
from src.observability.logger import PipelineLogger
from src.persistence.database import DatabaseManager
from src.persistence.repositories import AuditRepository, ValidationRepository
from src.validation.registry import RuleRegistry


# ---------------------------------------------------------------------------
# Schema YAML → SchemaDefinition converter
# ---------------------------------------------------------------------------


def _schema_from_dict(raw: dict[str, Any]) -> SchemaDefinition:
    """Convert a raw YAML schema dictionary to a :class:`SchemaDefinition`.

    Expected YAML structure::

        name: sales_data
        version: "1.2.0"
        description: "Monthly sales records"
        columns:
          - name: order_id
            dtype: integer
            nullable: false
            unique: true
          - name: customer_name
            dtype: string
            nullable: false
            constraints:
              - constraint_type: pattern
                value: "^[A-Za-z ]+$"
                message: "Name must contain only letters and spaces"

    Args:
        raw: Dictionary loaded from a YAML schema file.

    Returns:
        Validated :class:`~src.common.models.SchemaDefinition` instance.
    """
    columns: list[ColumnDefinition] = []

    for col_raw in raw.get("columns", []):
        constraints: list[ColumnConstraint] = []
        for c in col_raw.get("constraints", []):
            constraints.append(
                ColumnConstraint(
                    constraint_type=str(c.get("constraint_type", "")),
                    value=c.get("value"),
                    message=str(c.get("message", "")),
                )
            )

        columns.append(
            ColumnDefinition(
                name=str(col_raw["name"]),
                dtype=str(col_raw.get("dtype", "string")),
                nullable=bool(col_raw.get("nullable", True)),
                unique=bool(col_raw.get("unique", False)),
                constraints=constraints,
                description=str(col_raw.get("description", "")),
                tags=list(col_raw.get("tags", [])),
                is_sensitive=bool(col_raw.get("is_sensitive", False)),
            )
        )

    return SchemaDefinition(
        name=str(raw.get("name", "unnamed_schema")),
        version=str(raw.get("version", "1.0.0")),
        columns=columns,
        description=str(raw.get("description", "")),
    )


# ---------------------------------------------------------------------------
# Quality score computation
# ---------------------------------------------------------------------------


def _compute_quality_score(
    df: pd.DataFrame,
    rule_results: list[RuleResult],
    schema: SchemaDefinition | None,
) -> QualityScore:
    """Compute the four quality dimensions and the weighted overall score.

    Dimension definitions:

    - **Completeness**: Fraction of non-null cells across all columns.
    - **Validity**: Fraction of quality + schema rules that passed
      (weighted by total_count where available).
    - **Consistency**: Fraction of pattern-match rule checks that passed.
      Falls back to the schema/quality pass rate if no pattern rules ran.
    - **Uniqueness**: Fraction of non-duplicate rows in the full DataFrame.

    Args:
        df: The validated DataFrame.
        rule_results: List of executed rule results.
        schema: The schema that was used, or ``None`` if no schema was applied.

    Returns:
        A :class:`~src.common.models.QualityScore` with all dimensions populated.
    """
    total_cells = df.size
    completeness = (
        float(df.notna().sum().sum()) / total_cells if total_cells > 0 else 1.0
    )

    # Validity: pass rate across schema + quality rules (weighted by total_count)
    validity_rules = [
        r for r in rule_results
        if r.rule_type in (RuleType.SCHEMA, RuleType.QUALITY)
    ]
    if validity_rules:
        weighted_pass = sum(
            (r.total_count - r.failed_count) for r in validity_rules if r.total_count > 0
        )
        weighted_total = sum(r.total_count for r in validity_rules if r.total_count > 0)
        validity = weighted_pass / weighted_total if weighted_total > 0 else float(
            all(r.passed for r in validity_rules)
        )
    else:
        validity = 1.0

    # Consistency: based on pattern-match rule pass rates
    pattern_rules = [
        r for r in rule_results if r.rule_name == "pattern_match"
    ]
    if pattern_rules:
        pattern_passes = sum(
            (r.total_count - r.failed_count) for r in pattern_rules if r.total_count > 0
        )
        pattern_totals = sum(r.total_count for r in pattern_rules if r.total_count > 0)
        consistency = pattern_passes / pattern_totals if pattern_totals > 0 else float(
            all(r.passed for r in pattern_rules)
        )
    else:
        # Fall back to overall schema/quality pass rate
        consistency = validity

    # Uniqueness: fraction of non-duplicate rows
    total_rows = len(df)
    if total_rows > 0:
        duplicates = int(df.duplicated().sum())
        uniqueness = (total_rows - duplicates) / total_rows
    else:
        uniqueness = 1.0

    overall = (
        QUALITY_WEIGHT_COMPLETENESS * completeness
        + QUALITY_WEIGHT_VALIDITY * validity
        + QUALITY_WEIGHT_CONSISTENCY * consistency
        + QUALITY_WEIGHT_UNIQUENESS * uniqueness
    )

    return QualityScore(
        completeness=round(completeness, 6),
        validity=round(validity, 6),
        consistency=round(consistency, 6),
        uniqueness=round(uniqueness, 6),
        overall=round(overall, 6),
    )


# ---------------------------------------------------------------------------
# Validation Engine
# ---------------------------------------------------------------------------


class ValidationEngine:
    """Orchestrates full validation for a single dataset.

    The engine:

    1. Locates and loads the schema YAML (by path or by searching the
       configured schema directory for a file matching the dataset name).
    2. Converts the raw YAML into a :class:`~src.common.models.SchemaDefinition`.
    3. Determines which rules to run (schema rules always run; additional
       quality/referential rules are read from the config).
    4. Runs all rules in parallel via :class:`~concurrent.futures.ThreadPoolExecutor`.
    5. Computes a :class:`~src.common.models.QualityScore` from the results.
    6. Persists the :class:`~src.common.models.ValidationReport` via
       :class:`~src.persistence.repositories.ValidationRepository`.
    7. Emits an :class:`~src.common.models.AuditEvent`.

    Args:
        config: Application configuration.
        db: Initialised database manager.
        logger: Structured pipeline logger.
        validation_repo: Repository for persisting validation results.
        audit_repo: Repository for persisting audit events.
        max_workers: Thread-pool size for parallel rule execution.
            Defaults to ``4``.
    """

    def __init__(
        self,
        config: AppConfig,
        db: DatabaseManager,
        logger: PipelineLogger,
        validation_repo: ValidationRepository | None = None,
        audit_repo: AuditRepository | None = None,
        max_workers: int = 4,
    ) -> None:
        self._config = config
        self._db = db
        self._logger = logger
        self._validation_repo = validation_repo
        self._audit_repo = audit_repo
        self._max_workers = max_workers

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def validate(
        self,
        df: pd.DataFrame,
        dataset: Dataset,
        schema_path: str | None,
        correlation_id: str,
    ) -> ValidationReport:
        """Run all applicable validation rules and return a consolidated report.

        Args:
            df: The dataset DataFrame to validate.
            dataset: Metadata model for the dataset (used for IDs and naming).
            schema_path: Explicit path to a schema YAML file. When ``None``,
                the engine searches the configured schema directory for a YAML
                whose ``name`` field matches the dataset name, or falls back
                to a file named ``<dataset_name>.yaml``.
            correlation_id: Trace identifier propagated to all sub-operations.

        Returns:
            A fully populated :class:`~src.common.models.ValidationReport`.

        Raises:
            SchemaNotFoundError: If no schema file can be located and one is
                required (currently the engine runs without a schema but logs
                a warning).
        """
        run_start = utc_now()

        self._logger.info(
            "Validation started",
            dataset_id=dataset.dataset_id,
            dataset_name=dataset.name,
            correlation_id=correlation_id,
        )

        # ------------------------------------------------------------------
        # 1. Load schema
        # ------------------------------------------------------------------
        schema: SchemaDefinition | None = None
        schema_name = ""

        resolved_path = self._resolve_schema_path(schema_path, dataset.name)
        if resolved_path:
            try:
                raw = load_schema_config(resolved_path)
                schema = _schema_from_dict(raw)
                schema_name = schema.name
                self._logger.info(
                    "Schema loaded",
                    schema_name=schema_name,
                    schema_version=schema.version,
                    schema_path=str(resolved_path),
                    correlation_id=correlation_id,
                )
            except Exception as exc:
                self._logger.warning(
                    "Failed to load schema; continuing without schema validation.",
                    schema_path=str(resolved_path),
                    error=str(exc),
                    correlation_id=correlation_id,
                )
        else:
            self._logger.warning(
                "No schema found; schema validation rules will be skipped.",
                dataset_name=dataset.name,
                correlation_id=correlation_id,
            )

        # Use a dummy empty schema when none is available so quality rules can
        # still run.
        effective_schema = schema or SchemaDefinition(name="__none__", columns=[])

        # ------------------------------------------------------------------
        # 2. Determine rule set
        # ------------------------------------------------------------------
        rule_configs = self._build_rule_configs(effective_schema)

        # ------------------------------------------------------------------
        # 3. Execute rules in parallel
        # ------------------------------------------------------------------
        rule_results: list[RuleResult] = self._execute_rules(
            df, effective_schema, rule_configs, correlation_id
        )

        # ------------------------------------------------------------------
        # 4. Compute quality score
        # ------------------------------------------------------------------
        quality_score = _compute_quality_score(df, rule_results, schema)

        # ------------------------------------------------------------------
        # 5. Aggregate report
        # ------------------------------------------------------------------
        rules_passed = sum(1 for r in rule_results if r.passed)
        rules_failed = len(rule_results) - rules_passed

        # A validation passes when all ERROR-severity rules pass.
        overall_passed = all(
            r.passed for r in rule_results if r.severity == Severity.ERROR
        )

        elapsed = duration_ms(run_start)

        report = ValidationReport(
            validation_id=generate_id(),
            dataset_id=dataset.dataset_id,
            schema_name=schema_name,
            passed=overall_passed,
            total_rules=len(rule_results),
            rules_passed=rules_passed,
            rules_failed=rules_failed,
            rule_results=rule_results,
            quality_score=quality_score,
            executed_at=run_start,
            duration_ms=round(elapsed, 3),
            correlation_id=correlation_id,
        )

        self._logger.info(
            "Validation complete",
            dataset_id=dataset.dataset_id,
            passed=overall_passed,
            rules_run=len(rule_results),
            rules_passed=rules_passed,
            rules_failed=rules_failed,
            quality_overall=round(quality_score.overall, 4),
            duration_ms=round(elapsed, 2),
            correlation_id=correlation_id,
        )

        # ------------------------------------------------------------------
        # 6. Persist report
        # ------------------------------------------------------------------
        if self._validation_repo is not None:
            try:
                self._validation_repo.save(report)
            except Exception as exc:
                self._logger.warning(
                    "Failed to persist validation report",
                    error=str(exc),
                    correlation_id=correlation_id,
                )

        # ------------------------------------------------------------------
        # 7. Audit event
        # ------------------------------------------------------------------
        self._emit_audit_event(
            dataset=dataset,
            report=report,
            correlation_id=correlation_id,
            elapsed=elapsed,
        )

        return report

    # ------------------------------------------------------------------
    # Internal: schema resolution
    # ------------------------------------------------------------------

    def _resolve_schema_path(
        self,
        explicit_path: str | None,
        dataset_name: str,
    ) -> Path | None:
        """Locate the schema YAML file.

        Priority:
        1. Explicit path provided by the caller.
        2. ``<schema_dir>/<dataset_name>.yaml``
        3. ``<schema_dir>/<dataset_name>.yml``

        Args:
            explicit_path: Optional caller-supplied path.
            dataset_name: Dataset name used to construct a candidate filename.

        Returns:
            Resolved :class:`~pathlib.Path` or ``None`` if not found.
        """
        if explicit_path:
            p = Path(explicit_path)
            return p if p.exists() else None

        schema_dir = Path(self._config.validation.schema_dir or str(DEFAULT_SCHEMA_DIR))
        for ext in (".yaml", ".yml"):
            candidate = schema_dir / f"{dataset_name}{ext}"
            if candidate.exists():
                return candidate

        # Also check for a default schema configured globally
        default_schema = self._config.validation.default_schema
        if default_schema:
            p = Path(default_schema)
            if p.exists():
                return p
            candidate = schema_dir / default_schema
            if candidate.exists():
                return candidate

        return None

    # ------------------------------------------------------------------
    # Internal: rule configuration
    # ------------------------------------------------------------------

    def _build_rule_configs(
        self,
        schema: SchemaDefinition,
    ) -> list[dict[str, Any]]:
        """Construct the list of rule+config dicts to execute.

        Always includes the three schema rules (required_columns, data_type,
        column_order) when a real schema is available. Also includes not_null
        and unique rules derived from the schema column definitions.

        Returns a list of dicts with keys:
            - ``rule_name``: str
            - ``config``: dict of rule-specific config

        Args:
            schema: Effective schema definition.

        Returns:
            List of ``{"rule_name": ..., "config": {...}}`` dicts.
        """
        rules: list[dict[str, Any]] = []
        has_real_schema = schema.name != "__none__"

        if has_real_schema:
            # Core schema structural rules
            rules.append({"rule_name": "required_columns", "config": {}})
            rules.append({"rule_name": "data_type", "config": {}})
            rules.append({"rule_name": "column_order", "config": {}})

            # not_null: one run covering all non-nullable columns
            non_nullable = schema.required_columns
            if non_nullable:
                rules.append({
                    "rule_name": "not_null",
                    "config": {"columns": non_nullable},
                })

            # unique: one run per unique-flagged column
            unique_cols = [c.name for c in schema.columns if c.unique]
            for col in unique_cols:
                rules.append({
                    "rule_name": "unique",
                    "config": {"columns": [col]},
                })

            # Constraint-based rules from schema column definitions
            for col_def in schema.columns:
                for constraint in col_def.constraints:
                    rule_cfg = self._constraint_to_rule_config(col_def.name, constraint)
                    if rule_cfg:
                        rules.append(rule_cfg)

        return rules

    def _constraint_to_rule_config(
        self,
        col_name: str,
        constraint: ColumnConstraint,
    ) -> dict[str, Any] | None:
        """Convert a :class:`~src.common.models.ColumnConstraint` to a rule config dict.

        Supported constraint types:
            - ``pattern`` → PatternMatchRule
            - ``min`` → RangeCheckRule (min only)
            - ``max`` → RangeCheckRule (max only)
            - ``min_max`` → RangeCheckRule (both bounds, value must be a dict)
            - ``foreign_key`` → ForeignKeyRule

        Args:
            col_name: Column that owns this constraint.
            constraint: The constraint model.

        Returns:
            Rule config dict or ``None`` for unsupported constraint types.
        """
        ct = constraint.constraint_type

        if ct == "pattern":
            return {
                "rule_name": "pattern_match",
                "config": {"column": col_name, "pattern": str(constraint.value)},
            }
        if ct == "min":
            return {
                "rule_name": "range_check",
                "config": {"column": col_name, "min": constraint.value},
            }
        if ct == "max":
            return {
                "rule_name": "range_check",
                "config": {"column": col_name, "max": constraint.value},
            }
        if ct == "min_max" and isinstance(constraint.value, dict):
            return {
                "rule_name": "range_check",
                "config": {
                    "column": col_name,
                    "min": constraint.value.get("min"),
                    "max": constraint.value.get("max"),
                },
            }
        if ct == "foreign_key" and isinstance(constraint.value, dict):
            cfg = {"column": col_name, **constraint.value}
            return {"rule_name": "foreign_key", "config": cfg}

        return None

    # ------------------------------------------------------------------
    # Internal: parallel rule execution
    # ------------------------------------------------------------------

    def _execute_rules(
        self,
        df: pd.DataFrame,
        schema: SchemaDefinition,
        rule_configs: list[dict[str, Any]],
        correlation_id: str,
    ) -> list[RuleResult]:
        """Execute all configured rules via a thread-pool and collect results.

        Rules that raise unexpected exceptions produce an ERROR-level
        RuleResult rather than propagating the exception, ensuring the
        engine always returns a complete report.

        Args:
            df: Dataset to validate.
            schema: Effective schema definition.
            rule_configs: List of ``{rule_name, config}`` dicts.
            correlation_id: Trace identifier.

        Returns:
            Ordered list of :class:`~src.common.models.RuleResult` objects.
        """
        if not rule_configs:
            return []

        results: list[RuleResult] = []

        with ThreadPoolExecutor(max_workers=self._max_workers) as executor:
            future_to_cfg: dict[Future[RuleResult], dict[str, Any]] = {}

            for rule_cfg in rule_configs:
                rule_name: str = rule_cfg["rule_name"]
                config: dict = rule_cfg.get("config", {})

                if not RuleRegistry.has_rule(rule_name):
                    self._logger.warning(
                        f"Rule '{rule_name}' is not registered; skipping.",
                        correlation_id=correlation_id,
                    )
                    continue

                rule = RuleRegistry.get(rule_name)
                future = executor.submit(
                    self._run_single_rule, rule, df, schema, config, rule_name
                )
                future_to_cfg[future] = rule_cfg

            for future in as_completed(future_to_cfg):
                rule_cfg = future_to_cfg[future]
                try:
                    result = future.result()
                    results.append(result)
                    log_fn = self._logger.info if result.passed else self._logger.warning
                    log_fn(
                        f"Rule '{result.rule_name}' {'passed' if result.passed else 'FAILED'}",
                        rule=result.rule_name,
                        passed=result.passed,
                        failed_count=result.failed_count,
                        total_count=result.total_count,
                        duration_ms=round(result.duration_ms, 2),
                        correlation_id=correlation_id,
                    )
                except Exception as exc:
                    rule_name = rule_cfg.get("rule_name", "unknown")
                    self._logger.error(
                        f"Rule '{rule_name}' raised an unexpected exception",
                        error=str(exc),
                        correlation_id=correlation_id,
                    )
                    results.append(
                        RuleResult(
                            rule_name=rule_name,
                            rule_type=RuleType.QUALITY,
                            passed=False,
                            severity=Severity.ERROR,
                            message=f"Rule raised exception: {exc}",
                            failed_count=0,
                            total_count=0,
                        )
                    )

        # Preserve deterministic ordering: sort by rule_name then rule_type
        results.sort(key=lambda r: (r.rule_type.value, r.rule_name))
        return results

    def _run_single_rule(
        self,
        rule,  # BaseValidationRule
        df: pd.DataFrame,
        schema: SchemaDefinition,
        config: dict,
        rule_name: str,
    ) -> RuleResult:
        """Execute one rule inside a thread-pool worker.

        Wraps any exception in a failed RuleResult to keep the engine robust.

        Args:
            rule: Instantiated rule object.
            df: Dataset DataFrame.
            schema: Effective schema.
            config: Rule-specific config.
            rule_name: Rule name for error reporting.

        Returns:
            RuleResult from the rule's validate() method.
        """
        return rule.validate(df, schema, config)

    # ------------------------------------------------------------------
    # Internal: audit event
    # ------------------------------------------------------------------

    def _emit_audit_event(
        self,
        *,
        dataset: Dataset,
        report: ValidationReport,
        correlation_id: str,
        elapsed: float,
    ) -> None:
        """Build and persist an AuditEvent for the validation run.

        Args:
            dataset: Validated dataset.
            report: Completed validation report.
            correlation_id: Trace identifier.
            elapsed: Duration of the run in milliseconds.
        """
        if self._audit_repo is None:
            return

        outcome = AUDIT_OUTCOME_SUCCESS if report.passed else AUDIT_OUTCOME_FAILURE

        event_hash = hash_string(
            f"{correlation_id}:validate:{report.validation_id}",
            algorithm="sha256",
        )

        event = AuditEvent(
            event_id=generate_id(),
            actor="system",
            command="validate",
            parameters={
                "dataset_id": dataset.dataset_id,
                "dataset_name": dataset.name,
                "validation_id": report.validation_id,
                "schema_name": report.schema_name,
                "total_rules": report.total_rules,
                "rules_passed": report.rules_passed,
                "rules_failed": report.rules_failed,
                "quality_overall": round(report.quality_score.overall, 4),
            },
            outcome=outcome,
            duration_ms=round(elapsed, 3),
            correlation_id=correlation_id,
            session_id="",
            error_message="" if report.passed else f"{report.rules_failed} rule(s) failed",
            error_type="",
            stage=PipelineStage.VALIDATE.value,
            event_hash=event_hash,
        )

        try:
            self._audit_repo.save(event)
        except Exception as exc:
            self._logger.warning(
                "Failed to persist validation audit event",
                error=str(exc),
                correlation_id=correlation_id,
            )

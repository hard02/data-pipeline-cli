"""
DataPipeline CLI — Abstract Base Validation Rule

Defines the contract that every concrete validation rule must fulfil.
Rules are stateless, thread-safe functions that receive a DataFrame and
schema context, and return a :class:`~src.common.models.RuleResult`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

from src.common.models import RuleResult, RuleType, SchemaDefinition, Severity


class BaseValidationRule(ABC):
    """Abstract base class for all validation rules.

    Concrete subclasses must implement :meth:`validate` and expose the
    three identity properties: :attr:`rule_name`, :attr:`rule_type`, and
    :attr:`severity`.

    Rules are designed to be **stateless**: every call to :meth:`validate`
    is independent and safe to execute concurrently across threads.

    Example implementation::

        class MyRule(BaseValidationRule):
            rule_name = "my_rule"
            rule_type = RuleType.QUALITY
            severity = Severity.WARNING

            def validate(
                self,
                df: pd.DataFrame,
                schema: SchemaDefinition,
                config: dict,
            ) -> RuleResult:
                # ... check logic ...
                return RuleResult(
                    rule_name=self.rule_name,
                    rule_type=self.rule_type,
                    passed=True,
                    severity=self.severity,
                    message="All values are valid.",
                    total_count=len(df),
                )
    """

    # ------------------------------------------------------------------
    # Identity properties — subclasses MUST override these at class level
    # ------------------------------------------------------------------

    @property
    @abstractmethod
    def rule_name(self) -> str:
        """Unique, snake_case identifier for this rule.

        Used as the registry key and surfaced in :class:`~src.common.models.RuleResult`.
        """

    @property
    @abstractmethod
    def rule_type(self) -> RuleType:
        """Category of this rule (SCHEMA, QUALITY, or REFERENTIAL)."""

    @property
    @abstractmethod
    def severity(self) -> Severity:
        """Default severity applied to failures produced by this rule."""

    # ------------------------------------------------------------------
    # Core contract
    # ------------------------------------------------------------------

    @abstractmethod
    def validate(
        self,
        df: pd.DataFrame,
        schema: SchemaDefinition,
        config: dict,
    ) -> RuleResult:
        """Execute the validation rule against a DataFrame.

        Args:
            df: The dataset to validate. The rule must not mutate this object.
            schema: Schema definition providing column metadata and constraints.
            config: Rule-specific configuration dictionary (from pipeline config
                or per-rule overrides). Implementations should define which keys
                they consume and fall back gracefully when keys are absent.

        Returns:
            A :class:`~src.common.models.RuleResult` describing the outcome.
            ``passed`` should be ``True`` even when ``severity`` is WARNING —
            it is up to the calling engine to decide policy.

        Note:
            This method will be called from a thread-pool executor; it must not
            rely on any shared mutable state.
        """

    # ------------------------------------------------------------------
    # Convenience helpers for subclasses
    # ------------------------------------------------------------------

    def _make_result(
        self,
        *,
        passed: bool,
        message: str,
        failed_count: int = 0,
        total_count: int = 0,
        sample_failures: list | None = None,
        duration_ms: float = 0.0,
        severity: Severity | None = None,
    ) -> RuleResult:
        """Convenience factory for building a :class:`RuleResult`.

        Args:
            passed: Whether the rule passed overall.
            message: Human-readable description of the outcome.
            failed_count: Number of rows/values that failed the check.
            total_count: Total number of rows/values checked.
            sample_failures: Up to ``MAX_SAMPLE_FAILURES`` example failures.
            duration_ms: How long the rule took to execute.
            severity: Override the class-level severity when needed.

        Returns:
            Constructed :class:`~src.common.models.RuleResult`.
        """
        return RuleResult(
            rule_name=self.rule_name,
            rule_type=self.rule_type,
            passed=passed,
            severity=severity if severity is not None else self.severity,
            message=message,
            failed_count=failed_count,
            total_count=total_count,
            sample_failures=sample_failures or [],
            duration_ms=duration_ms,
        )

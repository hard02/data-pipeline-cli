"""
DataPipeline CLI — Quality Report Generator

Builds a rich quality report dictionary from a Dataset and ValidationReport,
including quality score breakdowns, rule result tables, and recommendations.
"""

from __future__ import annotations

from typing import Any

from src.common.models import Dataset, RuleType, Severity, ValidationReport
from src.persistence.repositories import DatasetRepository, ValidationRepository


class QualityReportGenerator:
    """Generates quality report data from validation results.

    Produces a comprehensive report dictionary containing quality dimension
    scores (completeness, validity, consistency, uniqueness) with percentage
    breakdowns, individual rule results, failed rule details, and actionable
    recommendations.

    Args:
        val_repo: ValidationRepository for historical lookups.
        dataset_repo: DatasetRepository for dataset metadata lookups.
    """

    def __init__(
        self,
        val_repo: ValidationRepository,
        dataset_repo: DatasetRepository,
    ) -> None:
        self._val_repo = val_repo
        self._dataset_repo = dataset_repo

    def generate(
        self,
        dataset: Dataset,
        validation_report: ValidationReport,
    ) -> dict[str, Any]:
        """Generate the quality report dictionary.

        Args:
            dataset: The Dataset being reported on.
            validation_report: The ValidationReport from the validation engine.

        Returns:
            Report dictionary with keys:
                - ``dataset_info``: Dataset metadata summary.
                - ``quality_score``: Scores with labels and percentages per dimension.
                - ``rule_results``: List of per-rule result dicts.
                - ``failed_rules``: Detail on rules that failed.
                - ``summary``: Pass/fail counts, overall status.
                - ``recommendations``: List of recommendation strings.
        """
        qs = validation_report.quality_score

        quality_score: dict[str, Any] = {
            "overall": {
                "score": round(qs.overall, 4),
                "percentage": round(qs.overall * 100, 2),
                "label": _grade_label(qs.overall),
            },
            "completeness": {
                "score": round(qs.completeness, 4),
                "percentage": round(qs.completeness * 100, 2),
                "label": _grade_label(qs.completeness),
                "description": "Fraction of non-null values across all columns.",
            },
            "validity": {
                "score": round(qs.validity, 4),
                "percentage": round(qs.validity * 100, 2),
                "label": _grade_label(qs.validity),
                "description": "Fraction of values satisfying format and range rules.",
            },
            "consistency": {
                "score": round(qs.consistency, 4),
                "percentage": round(qs.consistency * 100, 2),
                "label": _grade_label(qs.consistency),
                "description": "Fraction of values with consistent patterns.",
            },
            "uniqueness": {
                "score": round(qs.uniqueness, 4),
                "percentage": round(qs.uniqueness * 100, 2),
                "label": _grade_label(qs.uniqueness),
                "description": "Fraction of non-duplicate rows.",
            },
        }

        rule_results: list[dict[str, Any]] = []
        failed_rules: list[dict[str, Any]] = []

        for rr in validation_report.rule_results:
            row: dict[str, Any] = {
                "rule_name": rr.rule_name,
                "rule_type": rr.rule_type.value,
                "passed": rr.passed,
                "severity": rr.severity.value,
                "message": rr.message,
                "failed_count": rr.failed_count,
                "total_count": rr.total_count,
                "pass_rate": round(rr.pass_rate * 100, 2),
                "duration_ms": round(rr.duration_ms, 2),
            }
            rule_results.append(row)

            if not rr.passed:
                failed_detail: dict[str, Any] = dict(row)
                failed_detail["sample_failures"] = rr.sample_failures[:5]
                failed_rules.append(failed_detail)

        recommendations = _build_quality_recommendations(
            qs=qs,
            failed_rules=failed_rules,
            validation_report=validation_report,
        )

        report: dict[str, Any] = {
            "report_type": "quality",
            "dataset_info": {
                "dataset_id": dataset.dataset_id,
                "name": dataset.name,
                "source_path": dataset.source_path,
                "version": dataset.version,
                "row_count": dataset.row_count,
                "column_count": dataset.column_count,
                "file_size_bytes": dataset.file_size_bytes,
                "ingested_at": dataset.ingested_at.isoformat(),
                "tags": dataset.tags,
            },
            "quality_score": quality_score,
            "summary": {
                "passed": validation_report.passed,
                "total_rules": validation_report.total_rules,
                "rules_passed": validation_report.rules_passed,
                "rules_failed": validation_report.rules_failed,
                "pass_rate": round(
                    validation_report.rules_passed / max(validation_report.total_rules, 1) * 100, 2
                ),
                "validation_id": validation_report.validation_id,
                "executed_at": validation_report.executed_at.isoformat(),
                "duration_ms": round(validation_report.duration_ms, 2),
            },
            "rule_results": rule_results,
            "failed_rules": failed_rules,
            "recommendations": recommendations,
        }
        return report


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _grade_label(score: float) -> str:
    """Return a letter-grade label for a 0-1 score."""
    if score >= 0.95:
        return "Excellent"
    if score >= 0.85:
        return "Good"
    if score >= 0.70:
        return "Fair"
    if score >= 0.50:
        return "Poor"
    return "Critical"


def _build_quality_recommendations(
    *,
    qs: Any,
    failed_rules: list[dict[str, Any]],
    validation_report: ValidationReport,
) -> list[str]:
    """Derive actionable recommendations from quality scores and failures."""
    recs: list[str] = []

    if qs.completeness < 0.85:
        recs.append(
            f"Completeness is {qs.completeness * 100:.1f}%. "
            "Investigate null values in the dataset and enforce NOT NULL constraints where applicable."
        )
    if qs.validity < 0.85:
        recs.append(
            f"Validity is {qs.validity * 100:.1f}%. "
            "Review format/range validation rules and fix data quality at the source."
        )
    if qs.consistency < 0.85:
        recs.append(
            f"Consistency is {qs.consistency * 100:.1f}%. "
            "Check for mixed formats or encoding issues within columns."
        )
    if qs.uniqueness < 0.85:
        recs.append(
            f"Uniqueness is {qs.uniqueness * 100:.1f}%. "
            "Deduplicate the source dataset or apply a deduplication transformation."
        )

    # Flag critical failures
    critical_failed = [r for r in failed_rules if r.get("severity") == "critical"]
    if critical_failed:
        names = ", ".join(r["rule_name"] for r in critical_failed[:3])
        recs.append(
            f"Critical rule(s) failed: {names}. Resolve before promoting this dataset."
        )

    if not recs:
        recs.append("All quality dimensions are within acceptable thresholds. No immediate action required.")

    return recs

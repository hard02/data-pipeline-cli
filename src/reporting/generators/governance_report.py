"""
DataPipeline CLI — Governance Report Generator

Builds a governance report dictionary from Dataset, GovernanceRecord, and
a compliance check result produced by StewardshipService.
"""

from __future__ import annotations

from typing import Any

from src.common.models import Dataset, GovernanceRecord


class GovernanceReportGenerator:
    """Generates governance report data from governance metadata and compliance.

    Produces a structured report dictionary covering ownership details,
    stewardship, data classification, lifecycle state, compliance status,
    and contextual recommendations. This class has no external dependencies
    (no repository access) and works purely with provided model instances.
    """

    def generate(
        self,
        dataset: Dataset,
        gov_record: GovernanceRecord,
        compliance: dict[str, Any],
    ) -> dict[str, Any]:
        """Generate the governance report dictionary.

        Args:
            dataset: The Dataset being reported on.
            gov_record: The GovernanceRecord containing metadata.
            compliance: Compliance check dict from StewardshipService.compliance_check().

        Returns:
            Report dictionary with keys:
                - ``report_type``: "governance"
                - ``dataset_info``: Basic dataset metadata.
                - ``ownership``: Owner and steward details.
                - ``classification``: Sensitivity classification and domain.
                - ``lifecycle``: Current lifecycle state and timestamps.
                - ``compliance_status``: Compliance check results.
                - ``tags``: Governance tags.
                - ``recommendations``: List of recommendation strings.
        """
        recommendations = _build_governance_recommendations(gov_record, compliance)

        report: dict[str, Any] = {
            "report_type": "governance",
            "dataset_info": {
                "dataset_id": dataset.dataset_id,
                "name": dataset.name,
                "source_path": dataset.source_path,
                "version": dataset.version,
                "row_count": dataset.row_count,
                "ingested_at": dataset.ingested_at.isoformat(),
            },
            "ownership": {
                "owner": gov_record.owner or "Not assigned",
                "steward": gov_record.steward or "Not assigned",
                "has_owner": bool(gov_record.owner),
                "has_steward": bool(gov_record.steward),
            },
            "classification": {
                "classification": gov_record.classification.value,
                "domain": gov_record.domain or "Not assigned",
                "has_domain": bool(gov_record.domain),
            },
            "lifecycle": {
                "state": gov_record.lifecycle_state.value,
                "created_at": gov_record.created_at.isoformat(),
                "updated_at": gov_record.updated_at.isoformat(),
                "governance_id": gov_record.governance_id,
                "correlation_id": gov_record.correlation_id,
            },
            "compliance_status": {
                "is_compliant": compliance.get("is_compliant", False),
                "has_owner": compliance.get("has_owner", False),
                "has_steward": compliance.get("has_steward", False),
                "has_domain": compliance.get("has_domain", False),
                "has_classification": compliance.get("has_classification", False),
                "compliance_notes": gov_record.compliance_notes or "",
            },
            "tags": gov_record.tags,
            "recommendations": recommendations,
        }
        return report


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _build_governance_recommendations(
    record: GovernanceRecord,
    compliance: dict[str, Any],
) -> list[str]:
    """Derive actionable recommendations from compliance results."""
    recs: list[str] = []

    if not compliance.get("has_owner"):
        recs.append(
            "No data owner is assigned. Assign an owner to ensure accountability "
            "and enable lifecycle management."
        )
    if not compliance.get("has_steward"):
        recs.append(
            "No data steward is assigned. Stewardship ensures data quality standards "
            "are maintained and access requests are handled."
        )
    if not compliance.get("has_domain"):
        recs.append(
            "No business domain is specified. Assign a domain to improve discoverability "
            "and enable domain-based access control."
        )
    if not compliance.get("has_classification"):
        recs.append(
            "Data classification is missing. Classify data sensitivity to enforce "
            "appropriate access controls and retention policies."
        )

    from src.common.models import DataClassification, LifecycleState
    if record.classification == DataClassification.RESTRICTED:
        recs.append(
            "This dataset is RESTRICTED. Ensure role-based access controls are in place "
            "and that the data is encrypted at rest and in transit."
        )
    elif record.classification == DataClassification.CONFIDENTIAL:
        recs.append(
            "This dataset is CONFIDENTIAL. Review access permissions and audit logs regularly."
        )

    if record.lifecycle_state == LifecycleState.DEPRECATED:
        recs.append(
            "Dataset is marked DEPRECATED. Communicate deprecation to all consumers "
            "and define an end-of-life date."
        )
    elif record.lifecycle_state == LifecycleState.ARCHIVED:
        recs.append(
            "Dataset is ARCHIVED. Ensure archival storage complies with retention policies."
        )

    if not recs:
        recs.append(
            "All governance requirements are met. Continue periodic stewardship reviews."
        )
    return recs

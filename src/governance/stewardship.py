"""
DataPipeline CLI — Stewardship Service

Provides steward assignment, retrieval, and compliance checking capabilities
over GovernanceRecord data. Generates summary metrics for stewardship health.
"""

from __future__ import annotations

from typing import Any

from src.common.models import GovernanceRecord
from src.common.utils import utc_now
from src.observability.logger import PipelineLogger
from src.persistence.repositories import GovernanceRepository


class StewardshipService:
    """Manages data stewardship assignments and compliance checks.

    Operates on GovernanceRecord entities to enforce that datasets have
    proper ownership, stewardship, domain classification, and data
    classification configured. Generates aggregate stewardship summaries
    useful for governance dashboards.

    Args:
        gov_repo: Repository providing GovernanceRecord persistence.
        logger: Structured logger instance.
    """

    # Required fields for full compliance
    _COMPLIANCE_FIELDS = ("owner", "steward", "domain", "classification")

    def __init__(self, gov_repo: GovernanceRepository, logger: PipelineLogger) -> None:
        self._repo = gov_repo
        self._logger = logger

    def assign_steward(
        self,
        dataset_id: str,
        steward: str,
        correlation_id: str,
    ) -> GovernanceRecord:
        """Assign or replace the data steward for a dataset.

        If no governance record exists, raises a ValueError. The updated
        record is re-persisted with a refreshed updated_at timestamp.

        Args:
            dataset_id: UUID of the target dataset.
            steward: Name or email of the new steward.
            correlation_id: Trace identifier for the originating request.

        Returns:
            The updated GovernanceRecord with the new steward.

        Raises:
            ValueError: If no governance record exists for the dataset.
        """
        existing = self._repo.find_by_dataset(dataset_id)
        if existing is None:
            raise ValueError(
                f"No governance record found for dataset_id={dataset_id}. "
                "Create a governance record before assigning a steward."
            )

        from src.common.models import GovernanceRecord as GR
        updated = GR(
            governance_id=existing.governance_id,
            dataset_id=existing.dataset_id,
            owner=existing.owner,
            steward=steward,
            domain=existing.domain,
            classification=existing.classification,
            lifecycle_state=existing.lifecycle_state,
            tags=existing.tags,
            compliance_notes=existing.compliance_notes,
            created_at=existing.created_at,
            updated_at=utc_now(),
            correlation_id=correlation_id,
        )
        self._repo.save(updated)
        self._logger.info(
            "Steward assigned",
            dataset_id=dataset_id,
            steward=steward,
            correlation_id=correlation_id,
        )
        return updated

    def get_steward(self, dataset_id: str) -> str:
        """Return the assigned steward for a dataset.

        Args:
            dataset_id: UUID of the dataset.

        Returns:
            The steward name/email string, or empty string if not set or
            no governance record exists.
        """
        record = self._repo.find_by_dataset(dataset_id)
        if record is None:
            self._logger.debug("No governance record for steward lookup", dataset_id=dataset_id)
            return ""
        return record.steward or ""

    def compliance_check(self, record: GovernanceRecord) -> dict[str, Any]:
        """Run a compliance check on a GovernanceRecord.

        Checks whether the four mandatory governance attributes are populated:
        owner, steward, domain, and classification. Returns a result dict
        with individual boolean flags and an overall ``is_compliant`` flag that
        is True only when all four attributes are non-empty.

        Args:
            record: The GovernanceRecord to evaluate.

        Returns:
            Dictionary with keys:
                - ``has_owner`` (bool): Owner is set.
                - ``has_steward`` (bool): Steward is set.
                - ``has_domain`` (bool): Domain is set.
                - ``has_classification`` (bool): Classification is set and not empty.
                - ``is_compliant`` (bool): All four attributes satisfied.
        """
        has_owner = bool(record.owner)
        has_steward = bool(record.steward)
        has_domain = bool(record.domain)
        has_classification = bool(record.classification and record.classification.value)

        is_compliant = has_owner and has_steward and has_domain and has_classification

        result: dict[str, Any] = {
            "has_owner": has_owner,
            "has_steward": has_steward,
            "has_domain": has_domain,
            "has_classification": has_classification,
            "is_compliant": is_compliant,
        }

        self._logger.debug(
            "Compliance check completed",
            dataset_id=record.dataset_id,
            is_compliant=is_compliant,
        )
        return result

    def generate_stewardship_summary(
        self, records: list[GovernanceRecord]
    ) -> dict[str, Any]:
        """Generate aggregate stewardship metrics from a list of records.

        Iterates over all provided governance records, runs compliance
        checks on each, and builds a summary suitable for reporting or
        monitoring dashboards.

        Args:
            records: List of GovernanceRecord instances to summarise.

        Returns:
            Dictionary with keys:
                - ``total_records`` (int): Number of records evaluated.
                - ``compliant_count`` (int): Records passing all compliance checks.
                - ``non_compliant_count`` (int): Records failing at least one check.
                - ``compliance_rate`` (float): Fraction (0-1) of compliant records.
                - ``missing_owner_count`` (int): Records lacking an owner.
                - ``missing_steward_count`` (int): Records lacking a steward.
                - ``missing_domain_count`` (int): Records lacking a domain.
                - ``missing_classification_count`` (int): Records lacking classification.
                - ``steward_assignments`` (dict): Steward → number of datasets mapping.
                - ``domain_breakdown`` (dict): Domain → count mapping.
                - ``lifecycle_breakdown`` (dict): LifecycleState → count mapping.
                - ``classification_breakdown`` (dict): DataClassification → count mapping.
                - ``non_compliant_datasets`` (list[str]): dataset_ids that failed checks.
        """
        total = len(records)
        compliant_count = 0
        missing_owner = 0
        missing_steward = 0
        missing_domain = 0
        missing_classification = 0
        steward_assignments: dict[str, int] = {}
        domain_breakdown: dict[str, int] = {}
        lifecycle_breakdown: dict[str, int] = {}
        classification_breakdown: dict[str, int] = {}
        non_compliant_datasets: list[str] = []

        for rec in records:
            check = self.compliance_check(rec)
            if check["is_compliant"]:
                compliant_count += 1
            else:
                non_compliant_datasets.append(rec.dataset_id)

            if not check["has_owner"]:
                missing_owner += 1
            if not check["has_steward"]:
                missing_steward += 1
            if not check["has_domain"]:
                missing_domain += 1
            if not check["has_classification"]:
                missing_classification += 1

            # Steward tallies
            if rec.steward:
                steward_assignments[rec.steward] = (
                    steward_assignments.get(rec.steward, 0) + 1
                )

            # Domain tallies
            if rec.domain:
                domain_breakdown[rec.domain] = domain_breakdown.get(rec.domain, 0) + 1

            # Lifecycle tallies
            lc_val = rec.lifecycle_state.value
            lifecycle_breakdown[lc_val] = lifecycle_breakdown.get(lc_val, 0) + 1

            # Classification tallies
            cls_val = rec.classification.value
            classification_breakdown[cls_val] = (
                classification_breakdown.get(cls_val, 0) + 1
            )

        compliance_rate = compliant_count / total if total > 0 else 0.0

        summary: dict[str, Any] = {
            "total_records": total,
            "compliant_count": compliant_count,
            "non_compliant_count": total - compliant_count,
            "compliance_rate": round(compliance_rate, 4),
            "missing_owner_count": missing_owner,
            "missing_steward_count": missing_steward,
            "missing_domain_count": missing_domain,
            "missing_classification_count": missing_classification,
            "steward_assignments": steward_assignments,
            "domain_breakdown": domain_breakdown,
            "lifecycle_breakdown": lifecycle_breakdown,
            "classification_breakdown": classification_breakdown,
            "non_compliant_datasets": non_compliant_datasets,
        }

        self._logger.info(
            "Stewardship summary generated",
            total=total,
            compliant=compliant_count,
            compliance_rate=compliance_rate,
        )
        return summary

"""
DataPipeline CLI — Governance Metadata Manager

Responsible for saving, retrieving, and updating governance metadata records
for datasets. Acts as the primary interface to the GovernanceRepository.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from src.common.models import DataClassification, GovernanceRecord, LifecycleState
from src.common.utils import generate_id, utc_now
from src.observability.logger import PipelineLogger
from src.persistence.repositories import GovernanceRepository


class MetadataManager:
    """Manages governance metadata for datasets.

    Provides a service layer over GovernanceRepository for saving,
    retrieving, and mutating GovernanceRecord entries. All mutations
    are tracked with updated timestamps and logged.

    Args:
        gov_repo: The governance repository for persistence.
        logger: Structured logger instance.
    """

    def __init__(self, gov_repo: GovernanceRepository, logger: PipelineLogger) -> None:
        self._repo = gov_repo
        self._logger = logger

    def save_governance(
        self,
        dataset_id: str,
        owner: str,
        steward: str,
        domain: str,
        classification: str,
        lifecycle_state: str,
        tags: list[str],
        correlation_id: str,
    ) -> GovernanceRecord:
        """Create and persist a new governance record for a dataset.

        If a record already exists for this dataset it will be replaced
        (the underlying repository uses INSERT OR REPLACE semantics).

        Args:
            dataset_id: UUID of the target dataset.
            owner: Name or email of the data owner.
            steward: Name or email of the data steward.
            domain: Business domain (e.g. "finance", "marketing").
            classification: Data classification string mapped to DataClassification.
            lifecycle_state: Lifecycle string mapped to LifecycleState.
            tags: Free-form list of string tags.
            correlation_id: Trace identifier for the originating pipeline run.

        Returns:
            The persisted GovernanceRecord.
        """
        try:
            cls_enum = DataClassification(classification.lower())
        except ValueError:
            cls_enum = DataClassification.INTERNAL

        try:
            lc_enum = LifecycleState(lifecycle_state.lower())
        except ValueError:
            lc_enum = LifecycleState.ACTIVE

        now = utc_now()
        record = GovernanceRecord(
            governance_id=generate_id(),
            dataset_id=dataset_id,
            owner=owner,
            steward=steward,
            domain=domain,
            classification=cls_enum,
            lifecycle_state=lc_enum,
            tags=list(tags),
            created_at=now,
            updated_at=now,
            correlation_id=correlation_id,
        )
        self._repo.save(record)
        self._logger.info(
            "Governance record saved",
            dataset_id=dataset_id,
            governance_id=record.governance_id,
            owner=owner,
            classification=cls_enum.value,
        )
        return record

    def get_governance(self, dataset_id: str) -> GovernanceRecord | None:
        """Retrieve the most recent governance record for a dataset.

        Args:
            dataset_id: UUID of the dataset to look up.

        Returns:
            The GovernanceRecord if found, else None.
        """
        record = self._repo.find_by_dataset(dataset_id)
        if record:
            self._logger.debug(
                "Governance record found",
                dataset_id=dataset_id,
                governance_id=record.governance_id,
            )
        else:
            self._logger.debug("No governance record found", dataset_id=dataset_id)
        return record

    def list_governance(self, limit: int = 100) -> list[GovernanceRecord]:
        """List all governance records, most recently updated first.

        Args:
            limit: Maximum number of records to return.

        Returns:
            List of GovernanceRecord instances.
        """
        records = self._repo.list_all(limit=limit)
        self._logger.debug("Listed governance records", count=len(records))
        return records

    def update_lifecycle(self, dataset_id: str, new_state: str) -> GovernanceRecord:
        """Update the lifecycle state of a dataset's governance record.

        Loads the existing record, applies the new lifecycle state, then
        re-persists with a refreshed updated_at timestamp.

        Args:
            dataset_id: UUID of the dataset whose lifecycle should be updated.
            new_state: The new LifecycleState value string.

        Returns:
            The updated GovernanceRecord.

        Raises:
            ValueError: If no governance record exists for the dataset.
        """
        existing = self._repo.find_by_dataset(dataset_id)
        if existing is None:
            raise ValueError(
                f"No governance record found for dataset_id={dataset_id}. "
                "Save governance metadata before updating lifecycle."
            )

        try:
            lc_enum = LifecycleState(new_state.lower())
        except ValueError:
            raise ValueError(
                f"Invalid lifecycle state: '{new_state}'. "
                f"Valid values: {[e.value for e in LifecycleState]}"
            )

        updated = GovernanceRecord(
            governance_id=existing.governance_id,
            dataset_id=existing.dataset_id,
            owner=existing.owner,
            steward=existing.steward,
            domain=existing.domain,
            classification=existing.classification,
            lifecycle_state=lc_enum,
            tags=existing.tags,
            compliance_notes=existing.compliance_notes,
            created_at=existing.created_at,
            updated_at=utc_now(),
            correlation_id=existing.correlation_id,
        )
        self._repo.save(updated)
        self._logger.info(
            "Lifecycle state updated",
            dataset_id=dataset_id,
            old_state=existing.lifecycle_state.value,
            new_state=lc_enum.value,
        )
        return updated

"""
DataPipeline CLI — Governance Engine

Orchestrates the full governance workflow: saving metadata, running compliance
checks, recording audit events, and returning the GovernanceRecord.
"""

from __future__ import annotations

from typing import Any

from src.common.config import AppConfig
from src.common.exceptions import GovernanceError, MissingOwnerError
from src.common.models import Dataset, GovernanceRecord
from src.common.utils import generate_id, utc_now
from src.observability.logger import PipelineLogger
from src.persistence.database import DatabaseManager
from src.persistence.repositories import AuditRepository, GovernanceRepository
from src.governance.metadata import MetadataManager
from src.governance.stewardship import StewardshipService


class GovernanceEngine:
    """Orchestrates governance metadata capture and compliance checking.

    Combines MetadataManager and StewardshipService to provide a single
    high-level entry point called by the pipeline runner. After saving
    metadata and running compliance, it writes an audit event so every
    governance action is permanently traceable.

    Args:
        config: Application configuration instance.
        db: Initialised DatabaseManager.
        logger: Structured logger instance.
    """

    def __init__(
        self,
        config: AppConfig,
        db: DatabaseManager,
        logger: PipelineLogger,
    ) -> None:
        self._config = config
        self._db = db
        self._logger = logger

        gov_repo = GovernanceRepository(db)
        self._metadata_mgr = MetadataManager(gov_repo, logger)
        self._stewardship = StewardshipService(gov_repo, logger)
        self._audit_repo = AuditRepository(db)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(
        self,
        dataset: Dataset,
        correlation_id: str,
        owner: str = "",
        steward: str = "",
        domain: str = "",
        classification: str = "internal",
    ) -> GovernanceRecord:
        """Execute the governance workflow for a dataset.

        Steps:
            1. Resolve owner/steward/domain from args or config defaults.
            2. Enforce owner requirement if ``governance.require_owner`` is set.
            3. Save governance metadata via MetadataManager.
            4. Run compliance check via StewardshipService.
            5. Record an audit event for the governance action.

        Args:
            dataset: The ingested Dataset to govern.
            correlation_id: Trace ID linking this to the full pipeline run.
            owner: Data owner override; falls back to config.
            steward: Data steward override; falls back to config.
            domain: Business domain override; falls back to config.
            classification: Data classification; falls back to "internal".

        Returns:
            The saved GovernanceRecord.

        Raises:
            MissingOwnerError: If ``require_owner`` is True and no owner is provided.
            GovernanceError: If metadata save or compliance fails unexpectedly.
        """
        from src.common.utils import duration_ms, utc_now
        start = utc_now()

        # Resolve from config defaults when not explicitly supplied
        gov_cfg = self._config.governance
        resolved_owner = owner or gov_cfg.owner
        resolved_steward = steward or gov_cfg.steward
        resolved_domain = domain or gov_cfg.domain
        resolved_classification = classification or gov_cfg.classification
        merged_tags = list(set(dataset.tags + gov_cfg.tags))

        # Enforce owner requirement
        if gov_cfg.require_owner and not resolved_owner:
            self._logger.error(
                "Governance failed: owner required but not provided",
                dataset_id=dataset.dataset_id,
            )
            raise MissingOwnerError()

        self._logger.info(
            "Governance run started",
            dataset_id=dataset.dataset_id,
            owner=resolved_owner,
            domain=resolved_domain,
            classification=resolved_classification,
        )

        try:
            record = self._metadata_mgr.save_governance(
                dataset_id=dataset.dataset_id,
                owner=resolved_owner,
                steward=resolved_steward,
                domain=resolved_domain,
                classification=resolved_classification,
                lifecycle_state="active",
                tags=merged_tags,
                correlation_id=correlation_id,
            )
        except Exception as exc:
            self._logger.error(
                "Failed to save governance metadata",
                dataset_id=dataset.dataset_id,
                error=str(exc),
            )
            raise GovernanceError(
                f"Governance metadata save failed: {exc}",
                remediation="Check database connectivity and governance config.",
            ) from exc

        # Run compliance check (non-blocking — only logs)
        compliance = self._stewardship.compliance_check(record)
        if not compliance["is_compliant"]:
            self._logger.warning(
                "Dataset governance is non-compliant",
                dataset_id=dataset.dataset_id,
                missing_fields=[
                    f
                    for f in ("owner", "steward", "domain", "classification")
                    if not compliance[f"has_{f}"]
                ],
            )

        # Record audit event
        elapsed = duration_ms(start)
        self._record_audit(
            dataset=dataset,
            record=record,
            compliance=compliance,
            correlation_id=correlation_id,
            duration_ms_val=elapsed,
        )

        self._logger.info(
            "Governance run complete",
            dataset_id=dataset.dataset_id,
            governance_id=record.governance_id,
            is_compliant=compliance["is_compliant"],
            duration_ms=elapsed,
        )
        return record

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _record_audit(
        self,
        *,
        dataset: Dataset,
        record: GovernanceRecord,
        compliance: dict[str, Any],
        correlation_id: str,
        duration_ms_val: float,
    ) -> None:
        """Write an AuditEvent for the governance action."""
        from src.common.models import AuditEvent
        from src.common.utils import generate_id, utc_now
        import hashlib

        event_id = generate_id()
        ts = utc_now()
        actor = "system"
        command = "governance.run"
        outcome = "success" if compliance["is_compliant"] else "partial"

        raw = f"{event_id}{ts.isoformat()}{actor}{command}{outcome}"
        event_hash = hashlib.sha256(raw.encode()).hexdigest()

        event = AuditEvent(
            event_id=event_id,
            timestamp=ts,
            actor=actor,
            command=command,
            parameters={
                "dataset_id": dataset.dataset_id,
                "governance_id": record.governance_id,
                "owner": record.owner,
                "steward": record.steward,
                "domain": record.domain,
                "classification": record.classification.value,
                "is_compliant": compliance["is_compliant"],
            },
            outcome=outcome,
            duration_ms=duration_ms_val,
            correlation_id=correlation_id,
            stage="governance",
            event_hash=event_hash,
        )
        try:
            self._audit_repo.save(event)
        except Exception as exc:
            self._logger.warning(
                "Failed to record governance audit event",
                error=str(exc),
                event_id=event_id,
            )

"""
DataPipeline CLI — Transformation Engine

Executes a sequence of named transforms against a DataFrame, recording
each step's outcome, timing, and affected-row count.  The engine operates
in **atomic** mode: if any step fails, all changes are rolled back and the
original DataFrame is returned alongside a ROLLED_BACK TransformationRun.

Usage::

    engine = TransformationEngine(config, db, logger)
    out_df, run = engine.transform(df, dataset, steps, correlation_id)
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from src.common.config import AppConfig
from src.common.exceptions import TransformRollbackError, TransformationError
from src.common.models import (
    Dataset,
    TransformationRun,
    TransformStatus,
    TransformStep,
)
from src.common.utils import duration_ms, ensure_dir, generate_id, utc_now
from src.observability.logger import PipelineLogger
from src.persistence.database import DatabaseManager
from src.persistence.repositories import TransformationRepository
from src.transformation.registry import TransformRegistry


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _df_hash(df: pd.DataFrame) -> str:
    """Compute a deterministic SHA-256 hash of a DataFrame's contents.

    The DataFrame is serialised to CSV bytes for hashing so that column
    order and dtypes are captured.

    Args:
        df: DataFrame to hash.

    Returns:
        Hex-encoded SHA-256 digest.
    """
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    return hashlib.sha256(csv_bytes).hexdigest()


def _output_path(config: AppConfig, dataset: Dataset, run_id: str) -> Path:
    """Construct the output CSV path for a transformed dataset.

    Args:
        config: Application configuration.
        dataset: Source dataset metadata.
        run_id: Unique transformation run identifier.

    Returns:
        Absolute :class:`~pathlib.Path` for the output CSV file.
    """
    from src.common.utils import sanitize_name

    out_dir = Path(config.output.directory) / "transformed"
    ensure_dir(out_dir)
    safe_name = sanitize_name(dataset.name)
    return out_dir / f"{safe_name}_{run_id[:8]}.csv"


# ---------------------------------------------------------------------------
# TransformationEngine
# ---------------------------------------------------------------------------


class TransformationEngine:
    """Execute a sequenced pipeline of data transformations.

    The engine:
    1. Snapshots the input DataFrame hash for lineage tracking.
    2. Iterates over each step definition, resolving the transform class
       from the :class:`~src.transformation.registry.TransformRegistry`.
    3. Records timing, status, and row deltas for each step as a
       :class:`~src.common.models.TransformStep`.
    4. On any step failure (atomic mode): raises
       :exc:`~src.common.exceptions.TransformRollbackError` and returns the
       original unmodified DataFrame.
    5. Persists the :class:`~src.common.models.TransformationRun` to the
       database via :class:`~src.persistence.repositories.TransformationRepository`.
    6. Saves the transformed DataFrame to a CSV under ``reports/transformed/``.

    Args:
        config: Loaded application configuration.
        db: Initialised :class:`~src.persistence.database.DatabaseManager`.
        logger: Bound :class:`~src.observability.logger.PipelineLogger`.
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
        self._registry = TransformRegistry.get_instance()
        self._repo = TransformationRepository(db)

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def transform(
        self,
        df: pd.DataFrame,
        dataset: Dataset,
        steps: list[dict[str, Any]],
        correlation_id: str,
    ) -> tuple[pd.DataFrame, TransformationRun]:
        """Apply a sequence of transformation steps to ``df``.

        Args:
            df: The input DataFrame to transform.
            dataset: Metadata for the dataset being transformed.
            steps: Ordered list of step dicts.  Each dict must contain:
                   ``transform`` (str) — registered transform name.
                   ``params`` (dict, optional) — transform parameters.
            correlation_id: Correlation identifier for the pipeline run.

        Returns:
            A 2-tuple of ``(transformed_df, TransformationRun)``.
            On rollback, the first element is the original ``df``.

        Raises:
            TransformRollbackError: If ``config.transformation.atomic`` is
                ``True`` and any step fails.
        """
        run_id = generate_id()
        started = utc_now()
        input_hash = _df_hash(df)

        log = self._logger.with_correlation(correlation_id)
        log.info(
            "Transformation run started",
            run_id=run_id,
            dataset_id=dataset.dataset_id,
            total_steps=len(steps),
        )

        run = TransformationRun(
            transformation_id=run_id,
            dataset_id=dataset.dataset_id,
            input_hash=input_hash,
            status=TransformStatus.RUNNING,
            started_at=started,
            correlation_id=correlation_id,
        )

        current_df = df.copy()
        original_df = df

        step_records: list[TransformStep] = []
        failed_step_name: str = ""
        rollback_reason: str = ""

        for idx, step_def in enumerate(steps):
            step_id = generate_id()
            transform_name: str = step_def.get("transform", "")
            params: dict[str, Any] = step_def.get("params", {})
            step_started = utc_now()

            step_rec = TransformStep(
                step_id=step_id,
                transform_name=transform_name,
                params=params,
                status=TransformStatus.RUNNING,
                started_at=step_started,
            )

            log.debug(
                f"Executing step {idx + 1}/{len(steps)}: {transform_name}",
                step_id=step_id,
                transform=transform_name,
                params=params,
            )

            try:
                transform_cls = self._registry.get(transform_name)
                transform_inst = transform_cls()

                rows_before = len(current_df)
                result_df = transform_inst.apply(current_df, params, log)
                rows_after = len(result_df)

                step_rec.status = TransformStatus.SUCCESS
                step_rec.rows_affected = abs(rows_before - rows_after)
                step_rec.completed_at = utc_now()
                step_rec.duration_ms = duration_ms(step_started, step_rec.completed_at)

                current_df = result_df

                log.info(
                    f"Step '{transform_name}' succeeded",
                    step_id=step_id,
                    rows_before=rows_before,
                    rows_after=rows_after,
                    duration_ms=step_rec.duration_ms,
                )

            except (TransformationError, Exception) as exc:
                step_rec.status = TransformStatus.FAILED
                step_rec.completed_at = utc_now()
                step_rec.duration_ms = duration_ms(step_started, step_rec.completed_at)
                step_rec.error_message = str(exc)
                failed_step_name = transform_name
                rollback_reason = str(exc)

                log.error(
                    f"Step '{transform_name}' failed",
                    step_id=step_id,
                    error=str(exc),
                    duration_ms=step_rec.duration_ms,
                )
                step_records.append(step_rec)
                break

            step_records.append(step_rec)

        # Determine final status
        has_failure = any(s.status == TransformStatus.FAILED for s in step_records)
        atomic = self._config.transformation.atomic

        completed_at = utc_now()

        if has_failure and atomic:
            run.status = TransformStatus.ROLLED_BACK
            run.steps = step_records
            run.completed_at = completed_at
            run.duration_ms = duration_ms(started, completed_at)
            run.input_hash = input_hash
            run.output_hash = input_hash  # unchanged

            self._persist_run(run)
            log.error(
                "Transformation rolled back — returning original DataFrame",
                run_id=run_id,
                failed_step=failed_step_name,
            )
            raise TransformRollbackError(failed_step_name, reason=rollback_reason)

        elif has_failure:
            # Non-atomic: continue with partial result
            run.status = TransformStatus.FAILED
        else:
            run.status = TransformStatus.SUCCESS

        # Save output CSV
        output_csv_path = _output_path(self._config, dataset, run_id)
        current_df.to_csv(output_csv_path, index=False)
        output_hash = _df_hash(current_df)

        run.output_hash = output_hash
        run.output_path = str(output_csv_path)
        run.steps = step_records
        run.completed_at = completed_at
        run.duration_ms = duration_ms(started, completed_at)

        self._persist_run(run)

        log.info(
            "Transformation run completed",
            run_id=run_id,
            status=run.status.value,
            output_path=run.output_path,
            duration_ms=run.duration_ms,
            steps_executed=len(step_records),
        )

        return current_df, run

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _persist_run(self, run: TransformationRun) -> None:
        """Save the transformation run record to the database.

        Swallows persistence errors and logs them so that a DB failure does
        not crash the pipeline.

        Args:
            run: The :class:`~src.common.models.TransformationRun` to persist.
        """
        try:
            self._repo.save(run)
        except Exception as exc:  # noqa: BLE001
            self._logger.warning(
                "Failed to persist TransformationRun",
                run_id=run.transformation_id,
                error=str(exc),
            )

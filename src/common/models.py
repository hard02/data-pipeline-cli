"""
DataPipeline CLI — Common Data Models

Pydantic v2 models used across all pipeline layers.
All IDs are UUID4 strings; all timestamps are ISO-8601 UTC.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class Severity(str, Enum):
    """Severity level for rule results and anomalies."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class RuleType(str, Enum):
    """Category of a validation rule."""

    SCHEMA = "schema"
    QUALITY = "quality"
    REFERENTIAL = "referential"


class TransformStatus(str, Enum):
    """Execution status of a transformation step or run."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    ROLLED_BACK = "rolled_back"


class LifecycleState(str, Enum):
    """Data lifecycle classification."""

    ACTIVE = "active"
    ARCHIVED = "archived"
    DEPRECATED = "deprecated"
    DELETED = "deleted"


class DataClassification(str, Enum):
    """Data sensitivity classification."""

    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


class ReportType(str, Enum):
    """Types of generated reports."""

    QUALITY = "quality"
    GOVERNANCE = "governance"
    AUDIT = "audit"
    LINEAGE = "lineage"
    ALL = "all"


class ReportFormat(str, Enum):
    """Output format for reports."""

    JSON = "json"
    MARKDOWN = "markdown"
    HTML = "html"
    CSV = "csv"


class PipelineStage(str, Enum):
    """Stages in a pipeline execution."""

    INGEST = "ingest"
    VALIDATE = "validate"
    TRANSFORM = "transform"
    ANOMALY_DETECT = "anomaly_detect"
    GOVERNANCE = "governance"
    LINEAGE = "lineage"
    REPORT = "report"


class PipelineStatus(str, Enum):
    """Overall pipeline run status."""

    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


class AnomalyCategory(str, Enum):
    """Category of anomaly finding."""

    STATISTICAL = "statistical"
    VOLUME = "volume"
    QUALITY = "quality"
    DISTRIBUTION = "distribution"


# ---------------------------------------------------------------------------
# Helper to generate unique IDs
# ---------------------------------------------------------------------------


def _new_id() -> str:
    return str(uuid.uuid4())


def _now_utc() -> datetime:
    return datetime.utcnow()


# ---------------------------------------------------------------------------
# Column & Schema models
# ---------------------------------------------------------------------------


class ColumnConstraint(BaseModel):
    """A constraint applied to a column value."""

    constraint_type: str  # e.g., "min", "max", "pattern", "allowed_values"
    value: Any
    message: str = ""


class ColumnDefinition(BaseModel):
    """Definition of a single column in a dataset schema."""

    name: str
    dtype: str  # "string", "integer", "float", "boolean", "date", "datetime"
    nullable: bool = True
    unique: bool = False
    constraints: list[ColumnConstraint] = Field(default_factory=list)
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    is_sensitive: bool = False


class SchemaDefinition(BaseModel):
    """Schema definition for a dataset."""

    schema_id: str = Field(default_factory=_new_id)
    name: str
    version: str = "1.0.0"
    columns: list[ColumnDefinition] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_now_utc)
    description: str = ""

    @property
    def required_columns(self) -> list[str]:
        return [c.name for c in self.columns if not c.nullable]

    @property
    def column_names(self) -> list[str]:
        return [c.name for c in self.columns]


# ---------------------------------------------------------------------------
# Dataset model
# ---------------------------------------------------------------------------


class Dataset(BaseModel):
    """Represents an ingested dataset."""

    dataset_id: str = Field(default_factory=_new_id)
    name: str
    source_path: str
    version: str = "1.0.0"
    row_count: int = 0
    column_count: int = 0
    file_size_bytes: int = 0
    file_hash: str = ""
    columns: list[str] = Field(default_factory=list)
    ingested_at: datetime = Field(default_factory=_now_utc)
    ingested_by: str = "system"
    correlation_id: str = Field(default_factory=_new_id)
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestionMetadata(BaseModel):
    """Metadata captured during ingestion."""

    file_path: str
    file_name: str
    file_size_bytes: int
    file_hash: str
    encoding: str = "utf-8"
    delimiter: str = ","
    row_count: int = 0
    column_count: int = 0
    columns: list[str] = Field(default_factory=list)
    ingested_at: datetime = Field(default_factory=_now_utc)
    duration_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Validation models
# ---------------------------------------------------------------------------


class RuleResult(BaseModel):
    """Result of executing a single validation rule."""

    rule_name: str
    rule_type: RuleType
    passed: bool
    severity: Severity = Severity.ERROR
    message: str = ""
    failed_count: int = 0
    total_count: int = 0
    sample_failures: list[Any] = Field(default_factory=list)
    executed_at: datetime = Field(default_factory=_now_utc)
    duration_ms: float = 0.0

    @property
    def pass_rate(self) -> float:
        if self.total_count == 0:
            return 1.0
        return (self.total_count - self.failed_count) / self.total_count


class QualityScore(BaseModel):
    """Computed quality dimensions for a dataset."""

    completeness: float = 0.0    # fraction of non-null values
    validity: float = 0.0        # fraction passing format/range rules
    consistency: float = 0.0     # fraction with consistent patterns
    uniqueness: float = 0.0      # fraction of non-duplicate rows
    overall: float = 0.0         # weighted average

    @field_validator("completeness", "validity", "consistency", "uniqueness", "overall")
    @classmethod
    def clamp_score(cls, v: float) -> float:
        return max(0.0, min(1.0, v))


class ValidationReport(BaseModel):
    """Aggregated result of all validation rule executions."""

    validation_id: str = Field(default_factory=_new_id)
    dataset_id: str
    schema_name: str = ""
    passed: bool = False
    total_rules: int = 0
    rules_passed: int = 0
    rules_failed: int = 0
    rule_results: list[RuleResult] = Field(default_factory=list)
    quality_score: QualityScore = Field(default_factory=QualityScore)
    executed_at: datetime = Field(default_factory=_now_utc)
    duration_ms: float = 0.0
    correlation_id: str = ""


# ---------------------------------------------------------------------------
# Transformation models
# ---------------------------------------------------------------------------


class TransformStep(BaseModel):
    """Result of a single transformation step."""

    step_id: str = Field(default_factory=_new_id)
    transform_name: str
    params: dict[str, Any] = Field(default_factory=dict)
    status: TransformStatus = TransformStatus.PENDING
    rows_affected: int = 0
    started_at: datetime = Field(default_factory=_now_utc)
    completed_at: datetime | None = None
    error_message: str = ""
    duration_ms: float = 0.0


class TransformationRun(BaseModel):
    """Full record of a transformation pipeline execution."""

    transformation_id: str = Field(default_factory=_new_id)
    dataset_id: str
    input_hash: str = ""
    output_hash: str = ""
    steps: list[TransformStep] = Field(default_factory=list)
    status: TransformStatus = TransformStatus.PENDING
    started_at: datetime = Field(default_factory=_now_utc)
    completed_at: datetime | None = None
    duration_ms: float = 0.0
    correlation_id: str = ""
    output_path: str = ""


# ---------------------------------------------------------------------------
# Anomaly models
# ---------------------------------------------------------------------------


class AnomalyFinding(BaseModel):
    """A single anomaly detected in the dataset."""

    finding_id: str = Field(default_factory=_new_id)
    column: str = ""
    category: AnomalyCategory
    detector_name: str
    severity: Severity
    description: str
    metric_value: float | None = None
    threshold_value: float | None = None
    affected_rows: int = 0
    recommended_action: str = ""
    detected_at: datetime = Field(default_factory=_now_utc)


class AnomalyReport(BaseModel):
    """Aggregated anomaly detection results."""

    report_id: str = Field(default_factory=_new_id)
    dataset_id: str
    findings: list[AnomalyFinding] = Field(default_factory=list)
    total_findings: int = 0
    critical_count: int = 0
    error_count: int = 0
    warning_count: int = 0
    detected_at: datetime = Field(default_factory=_now_utc)
    duration_ms: float = 0.0
    correlation_id: str = ""

    @property
    def has_critical(self) -> bool:
        return self.critical_count > 0


# ---------------------------------------------------------------------------
# Governance models
# ---------------------------------------------------------------------------


class GovernanceRecord(BaseModel):
    """Governance metadata for a dataset."""

    governance_id: str = Field(default_factory=_new_id)
    dataset_id: str
    owner: str = ""
    steward: str = ""
    domain: str = ""
    classification: DataClassification = DataClassification.INTERNAL
    lifecycle_state: LifecycleState = LifecycleState.ACTIVE
    tags: list[str] = Field(default_factory=list)
    compliance_notes: str = ""
    created_at: datetime = Field(default_factory=_now_utc)
    updated_at: datetime = Field(default_factory=_now_utc)
    correlation_id: str = ""

    @property
    def has_owner(self) -> bool:
        return bool(self.owner)

    @property
    def has_steward(self) -> bool:
        return bool(self.steward)


# ---------------------------------------------------------------------------
# Lineage models
# ---------------------------------------------------------------------------


class LineageRecord(BaseModel):
    """A single edge in the data lineage graph."""

    lineage_id: str = Field(default_factory=_new_id)
    source_dataset_id: str
    target_dataset_id: str
    operation: str  # "ingest", "validate", "transform", "derive", "export"
    operation_params: dict[str, Any] = Field(default_factory=dict)
    executed_by: str = "system"
    executed_at: datetime = Field(default_factory=_now_utc)
    correlation_id: str = ""
    stage: PipelineStage | None = None


# ---------------------------------------------------------------------------
# Audit models
# ---------------------------------------------------------------------------


class AuditEvent(BaseModel):
    """An immutable audit record of a pipeline action."""

    event_id: str = Field(default_factory=_new_id)
    timestamp: datetime = Field(default_factory=_now_utc)
    actor: str = "system"
    command: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    outcome: str  # "success", "failure", "partial"
    duration_ms: float = 0.0
    correlation_id: str = ""
    session_id: str = ""
    error_message: str = ""
    error_type: str = ""
    stage: str = ""
    event_hash: str = ""  # SHA256 tamper-detection hash


# ---------------------------------------------------------------------------
# Report models
# ---------------------------------------------------------------------------


class ReportMetadata(BaseModel):
    """Metadata for a generated report."""

    report_id: str = Field(default_factory=_new_id)
    dataset_id: str
    report_type: ReportType
    format: ReportFormat
    content_path: str = ""
    generated_at: datetime = Field(default_factory=_now_utc)
    generated_by: str = "system"
    size_bytes: int = 0
    correlation_id: str = ""


# ---------------------------------------------------------------------------
# Pipeline models
# ---------------------------------------------------------------------------


class StageResult(BaseModel):
    """Outcome of a single pipeline stage."""

    stage: PipelineStage
    status: PipelineStatus
    started_at: datetime = Field(default_factory=_now_utc)
    completed_at: datetime | None = None
    duration_ms: float = 0.0
    error_message: str = ""
    artifacts: dict[str, Any] = Field(default_factory=dict)


class PipelineResult(BaseModel):
    """Aggregated result of a full pipeline run."""

    run_id: str = Field(default_factory=_new_id)
    dataset_id: str
    dataset_name: str
    status: PipelineStatus
    stages: list[StageResult] = Field(default_factory=list)
    started_at: datetime = Field(default_factory=_now_utc)
    completed_at: datetime | None = None
    duration_ms: float = 0.0
    correlation_id: str = ""
    quality_score: QualityScore | None = None
    report_paths: dict[str, str] = Field(default_factory=dict)
    summary: str = ""

    @property
    def stages_completed(self) -> int:
        return sum(1 for s in self.stages if s.status == PipelineStatus.SUCCESS)

    @property
    def stages_failed(self) -> int:
        return sum(1 for s in self.stages if s.status == PipelineStatus.FAILED)

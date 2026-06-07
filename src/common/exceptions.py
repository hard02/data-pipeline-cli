"""
DataPipeline CLI — Exception Hierarchy

All application exceptions are categorized, carry remediation guidance,
and preserve internal stack traces while surfacing user-friendly messages.
"""

from __future__ import annotations


class DataPipelineError(Exception):
    """Base exception for all DataPipeline errors."""

    exit_code: int = 1
    category: str = "general"

    def __init__(self, message: str, *, remediation: str = "", details: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.remediation = remediation
        self.details = details

    def __str__(self) -> str:
        parts = [self.message]
        if self.details:
            parts.append(f"Details: {self.details}")
        if self.remediation:
            parts.append(f"Remediation: {self.remediation}")
        return " | ".join(parts)


# ---------------------------------------------------------------------------
# Ingestion errors
# ---------------------------------------------------------------------------


class IngestionError(DataPipelineError):
    """Raised when a dataset cannot be ingested."""

    category = "ingestion"

    def __init__(self, message: str, *, file_path: str = "", **kwargs: object) -> None:
        super().__init__(message, **kwargs)  # type: ignore[arg-type]
        self.file_path = file_path


class FileNotFoundError(IngestionError):  # noqa: A001
    """Raised when the target file does not exist."""

    exit_code = 2

    def __init__(self, file_path: str) -> None:
        super().__init__(
            f"File not found: {file_path}",
            file_path=file_path,
            remediation="Verify the file path and ensure the file exists.",
        )


class InvalidFileFormatError(IngestionError):
    """Raised when the file cannot be parsed as CSV."""

    exit_code = 3

    def __init__(self, file_path: str, *, reason: str = "") -> None:
        super().__init__(
            f"Cannot parse file as CSV: {file_path}",
            file_path=file_path,
            remediation="Ensure the file is a valid, non-empty CSV with consistent delimiters.",
            details=reason,
        )


class EmptyDatasetError(IngestionError):
    """Raised when the dataset contains no rows."""

    exit_code = 4

    def __init__(self, file_path: str) -> None:
        super().__init__(
            f"Dataset is empty: {file_path}",
            file_path=file_path,
            remediation="Verify the source file contains data rows beyond the header.",
        )


# ---------------------------------------------------------------------------
# Validation errors
# ---------------------------------------------------------------------------


class ValidationError(DataPipelineError):
    """Raised when schema or quality validation fails critically."""

    category = "validation"

    def __init__(self, message: str, *, rule_name: str = "", **kwargs: object) -> None:
        super().__init__(message, **kwargs)  # type: ignore[arg-type]
        self.rule_name = rule_name


class SchemaNotFoundError(ValidationError):
    """Raised when no schema config can be found for a dataset."""

    exit_code = 5

    def __init__(self, schema_name: str) -> None:
        super().__init__(
            f"Schema definition not found: {schema_name}",
            remediation=(
                "Create a schema YAML in configs/schema_definitions/ "
                "or pass --schema <path> to the validate command."
            ),
        )


class StrictValidationFailureError(ValidationError):
    """Raised in strict mode when any rule fails."""

    exit_code = 6

    def __init__(self, failed_rules: int) -> None:
        super().__init__(
            f"Strict validation failed: {failed_rules} rule(s) did not pass.",
            remediation=(
                "Review the validation report for details. "
                "Run without --strict to allow partial failures."
            ),
        )


# ---------------------------------------------------------------------------
# Transformation errors
# ---------------------------------------------------------------------------


class TransformationError(DataPipelineError):
    """Raised when a transformation fails."""

    category = "transformation"

    def __init__(self, message: str, *, transform_name: str = "", **kwargs: object) -> None:
        super().__init__(message, **kwargs)  # type: ignore[arg-type]
        self.transform_name = transform_name


class TransformRollbackError(TransformationError):
    """Raised when a transformation fails and rollback is triggered."""

    exit_code = 7

    def __init__(self, transform_name: str, *, reason: str = "") -> None:
        super().__init__(
            f"Transform '{transform_name}' failed and was rolled back.",
            transform_name=transform_name,
            remediation="Check transformation config and ensure input data is compatible.",
            details=reason,
        )


class UnknownTransformError(TransformationError):
    """Raised when a transform name is not registered."""

    exit_code = 8

    def __init__(self, transform_name: str) -> None:
        super().__init__(
            f"Unknown transformation: '{transform_name}'",
            transform_name=transform_name,
            remediation=(
                "Ensure the transform name matches a registered transform. "
                "Run 'datapipeline transform --list' to see available transforms."
            ),
        )


# ---------------------------------------------------------------------------
# Anomaly errors
# ---------------------------------------------------------------------------


class AnomalyError(DataPipelineError):
    """Raised when anomaly detection encounters a fatal problem."""

    category = "anomaly"


class DetectorNotFoundError(AnomalyError):
    """Raised when a configured detector is not registered."""

    exit_code = 9

    def __init__(self, detector_name: str) -> None:
        super().__init__(
            f"Anomaly detector not found: '{detector_name}'",
            remediation="Check the anomaly configuration and available detectors.",
        )


# ---------------------------------------------------------------------------
# Governance errors
# ---------------------------------------------------------------------------


class GovernanceError(DataPipelineError):
    """Raised when governance operations fail."""

    category = "governance"


class MissingOwnerError(GovernanceError):
    """Raised when required ownership metadata is missing."""

    exit_code = 10

    def __init__(self) -> None:
        super().__init__(
            "Dataset owner is required but not provided.",
            remediation=(
                "Pass --owner <name> to the command, or define 'owner' "
                "in the pipeline_config.yaml under 'governance'."
            ),
        )


# ---------------------------------------------------------------------------
# Persistence errors
# ---------------------------------------------------------------------------


class PersistenceError(DataPipelineError):
    """Raised when a database or file persistence operation fails."""

    category = "persistence"

    def __init__(self, message: str, *, operation: str = "", **kwargs: object) -> None:
        super().__init__(message, **kwargs)  # type: ignore[arg-type]
        self.operation = operation


class DatabaseInitError(PersistenceError):
    """Raised when the SQLite database cannot be initialized."""

    exit_code = 11

    def __init__(self, db_path: str, *, reason: str = "") -> None:
        super().__init__(
            f"Cannot initialize database at: {db_path}",
            operation="init",
            remediation="Ensure the parent directory exists and is writable.",
            details=reason,
        )


# ---------------------------------------------------------------------------
# Configuration errors
# ---------------------------------------------------------------------------


class ConfigurationError(DataPipelineError):
    """Raised when configuration loading or validation fails."""

    category = "configuration"
    exit_code = 12


class ConfigFileNotFoundError(ConfigurationError):
    """Raised when the configuration file is missing."""

    def __init__(self, config_path: str) -> None:
        super().__init__(
            f"Configuration file not found: {config_path}",
            remediation=(
                "Ensure 'configs/pipeline_config.yaml' exists, "
                "or pass --config <path> to the command."
            ),
        )


class InvalidConfigError(ConfigurationError):
    """Raised when the configuration file is malformed."""

    def __init__(self, config_path: str, *, reason: str = "") -> None:
        super().__init__(
            f"Invalid configuration: {config_path}",
            remediation="Validate the YAML structure against the configuration reference in docs/CONFIGURATION.md.",
            details=reason,
        )


# ---------------------------------------------------------------------------
# Reporting errors
# ---------------------------------------------------------------------------


class ReportingError(DataPipelineError):
    """Raised when report generation fails."""

    category = "reporting"
    exit_code = 13


class UnsupportedFormatError(ReportingError):
    """Raised when an unsupported report format is requested."""

    def __init__(self, fmt: str) -> None:
        super().__init__(
            f"Unsupported report format: '{fmt}'",
            remediation="Supported formats: json, markdown, html, csv.",
        )

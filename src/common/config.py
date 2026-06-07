"""
DataPipeline CLI — Configuration Loader

Reads pipeline_config.yaml, validates the structure with Pydantic,
and exposes a singleton AppConfig accessible throughout the application.

Environment variable overrides follow the pattern:
  DATAPIPELINE_<SECTION>_<KEY>=value
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator

from src.common.constants import (
    DEFAULT_ANOMALY_IQR_MULTIPLIER,
    DEFAULT_ANOMALY_ZSCORE_THRESHOLD,
    DEFAULT_CHUNK_SIZE,
    DEFAULT_CONFIG_PATH,
    DEFAULT_DB_PATH,
    DEFAULT_LOG_DIR,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_SCHEMA_DIR,
)
from src.common.exceptions import ConfigFileNotFoundError, InvalidConfigError


# ---------------------------------------------------------------------------
# Sub-config models
# ---------------------------------------------------------------------------


class IngestionConfig(BaseModel):
    chunk_size: int = DEFAULT_CHUNK_SIZE
    encoding: str = "utf-8"
    delimiter: str = ","
    skip_blank_lines: bool = True


class GovernanceConfig(BaseModel):
    owner: str = ""
    steward: str = ""
    domain: str = ""
    classification: str = "internal"
    tags: list[str] = Field(default_factory=list)
    require_owner: bool = False


class AnomalyConfig(BaseModel):
    zscore_threshold: float = DEFAULT_ANOMALY_ZSCORE_THRESHOLD
    iqr_multiplier: float = DEFAULT_ANOMALY_IQR_MULTIPLIER
    null_spike_threshold: float = 0.5
    duplicate_spike_threshold: float = 0.3
    volume_change_threshold: float = 0.5
    enabled_detectors: list[str] = Field(
        default_factory=lambda: [
            "zscore",
            "iqr",
            "null_spike",
            "duplicate_spike",
            "volume_anomaly",
        ]
    )


class OutputConfig(BaseModel):
    directory: str = str(DEFAULT_OUTPUT_DIR)
    formats: list[str] = Field(default_factory=lambda: ["json", "markdown"])
    report_types: list[str] = Field(default_factory=lambda: ["quality", "governance"])


class LoggingConfig(BaseModel):
    level: str = "INFO"
    directory: str = str(DEFAULT_LOG_DIR)
    json_logs: bool = True
    console_logs: bool = True


class ValidationConfig(BaseModel):
    strict: bool = False
    schema_dir: str = str(DEFAULT_SCHEMA_DIR)
    default_schema: str = ""
    max_sample_failures: int = 10


class TransformationConfig(BaseModel):
    steps: list[dict[str, Any]] = Field(default_factory=list)
    atomic: bool = True


class PersistenceConfig(BaseModel):
    db_path: str = str(DEFAULT_DB_PATH)


# ---------------------------------------------------------------------------
# Root config
# ---------------------------------------------------------------------------


class AppConfig(BaseModel):
    """Root application configuration loaded from pipeline_config.yaml."""

    version: str = "1.0.0"
    ingestion: IngestionConfig = Field(default_factory=IngestionConfig)
    validation: ValidationConfig = Field(default_factory=ValidationConfig)
    governance: GovernanceConfig = Field(default_factory=GovernanceConfig)
    anomaly: AnomalyConfig = Field(default_factory=AnomalyConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    transformation: TransformationConfig = Field(default_factory=TransformationConfig)
    persistence: PersistenceConfig = Field(default_factory=PersistenceConfig)
    extra: dict[str, Any] = Field(default_factory=dict)

    @field_validator("version")
    @classmethod
    def validate_version(cls, v: str) -> str:
        if not v:
            return "1.0.0"
        return v


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------


def load_config(config_path: str | Path | None = None) -> AppConfig:
    """Load and validate application configuration.

    Priority (highest to lowest):
        1. Environment variable overrides
        2. Provided config_path
        3. Default config path (configs/pipeline_config.yaml)
        4. Built-in defaults

    Args:
        config_path: Optional path to a YAML configuration file.

    Returns:
        Validated AppConfig instance.

    Raises:
        ConfigFileNotFoundError: If the config file path doesn't exist.
        InvalidConfigError: If the YAML is malformed or fails validation.
    """
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH

    raw: dict[str, Any] = {}

    if path.exists():
        try:
            with open(path, encoding="utf-8") as fh:
                loaded = yaml.safe_load(fh)
            if loaded and isinstance(loaded, dict):
                raw = loaded
        except yaml.YAMLError as exc:
            raise InvalidConfigError(str(path), reason=str(exc)) from exc
    elif config_path is not None:
        # Only raise if the user explicitly specified a path
        raise ConfigFileNotFoundError(str(path))
    # Otherwise use defaults (no config file required)

    # Apply environment variable overrides
    raw = _apply_env_overrides(raw)

    try:
        return AppConfig.model_validate(raw)
    except Exception as exc:
        raise InvalidConfigError(str(path), reason=str(exc)) from exc


def _apply_env_overrides(raw: dict[str, Any]) -> dict[str, Any]:
    """Apply DATAPIPELINE_* env vars as config overrides."""
    prefix = "DATAPIPELINE_"
    for key, val in os.environ.items():
        if not key.startswith(prefix):
            continue
        parts = key[len(prefix):].lower().split("_", 1)
        if len(parts) == 2:
            section, field = parts
            if section not in raw:
                raw[section] = {}
            if isinstance(raw[section], dict):
                raw[section][field] = val
    return raw


# ---------------------------------------------------------------------------
# Schema loader
# ---------------------------------------------------------------------------


def load_schema_config(schema_path: str | Path) -> dict[str, Any]:
    """Load a schema YAML file and return raw dict.

    Args:
        schema_path: Absolute or relative path to a schema YAML file.

    Returns:
        Raw schema dictionary.

    Raises:
        ConfigFileNotFoundError: If the schema file doesn't exist.
        InvalidConfigError: If the YAML is malformed.
    """
    path = Path(schema_path)
    if not path.exists():
        raise ConfigFileNotFoundError(str(path))
    try:
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        return data or {}
    except yaml.YAMLError as exc:
        raise InvalidConfigError(str(path), reason=str(exc)) from exc


# ---------------------------------------------------------------------------
# Singleton accessor
# ---------------------------------------------------------------------------

_config_instance: AppConfig | None = None


def get_config(config_path: str | Path | None = None) -> AppConfig:
    """Return the singleton AppConfig, loading it if not yet initialised."""
    global _config_instance  # noqa: PLW0603
    if _config_instance is None:
        _config_instance = load_config(config_path)
    return _config_instance


def reset_config() -> None:
    """Reset the singleton (used in tests)."""
    global _config_instance  # noqa: PLW0603
    _config_instance = None

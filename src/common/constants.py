"""
DataPipeline CLI — Application Constants

Centralised constants and type aliases to avoid magic strings/numbers
scattered through the codebase.
"""

from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "pipeline_config.yaml"
DEFAULT_SCHEMA_DIR = PROJECT_ROOT / "configs" / "schema_definitions"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "reports"
DEFAULT_METADATA_DIR = PROJECT_ROOT / "metadata"
DEFAULT_LINEAGE_DIR = PROJECT_ROOT / "lineage_store"
DEFAULT_AUDIT_DIR = PROJECT_ROOT / "audit_store"
DEFAULT_LOG_DIR = PROJECT_ROOT / "logs"
DEFAULT_DB_PATH = PROJECT_ROOT / "datapipeline.db"

# ---------------------------------------------------------------------------
# Processing
# ---------------------------------------------------------------------------

DEFAULT_CHUNK_SIZE: int = 10_000        # rows per chunk during ingestion
MAX_SAMPLE_FAILURES: int = 10          # max sample failures shown per rule
DEFAULT_ANOMALY_ZSCORE_THRESHOLD: float = 3.0
DEFAULT_ANOMALY_IQR_MULTIPLIER: float = 1.5
DEFAULT_NULL_SPIKE_THRESHOLD: float = 0.5   # 50% nulls triggers warning
DEFAULT_DUPLICATE_SPIKE_THRESHOLD: float = 0.3  # 30% dupes triggers warning
DEFAULT_VOLUME_CHANGE_THRESHOLD: float = 0.5    # 50% change triggers warning

# ---------------------------------------------------------------------------
# Quality score weights
# ---------------------------------------------------------------------------

QUALITY_WEIGHT_COMPLETENESS: float = 0.35
QUALITY_WEIGHT_VALIDITY: float = 0.30
QUALITY_WEIGHT_CONSISTENCY: float = 0.20
QUALITY_WEIGHT_UNIQUENESS: float = 0.15

# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

AUDIT_OUTCOME_SUCCESS = "success"
AUDIT_OUTCOME_FAILURE = "failure"
AUDIT_OUTCOME_PARTIAL = "partial"

# ---------------------------------------------------------------------------
# Supported column data types (canonical names)
# ---------------------------------------------------------------------------

SUPPORTED_DTYPES: frozenset[str] = frozenset(
    {
        "string",
        "integer",
        "float",
        "boolean",
        "date",
        "datetime",
        "timestamp",
        "json",
    }
)

# Pandas dtype mapping
DTYPE_TO_PANDAS: dict[str, str] = {
    "string": "object",
    "integer": "int64",
    "float": "float64",
    "boolean": "bool",
    "date": "object",
    "datetime": "object",
    "timestamp": "object",
    "json": "object",
}

# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

REPORT_EXTENSION_MAP: dict[str, str] = {
    "json": ".json",
    "markdown": ".md",
    "html": ".html",
    "csv": ".csv",
}

# ---------------------------------------------------------------------------
# CLI display
# ---------------------------------------------------------------------------

CLI_APP_NAME = "DataPipeline CLI"
CLI_APP_VERSION = "1.0.0"
CLI_APP_TAGLINE = "Enterprise Data Engineering, Governance & Lineage Platform"

BANNER_LINES = [
    f"[bold cyan]{CLI_APP_NAME}[/bold cyan] [dim]v{CLI_APP_VERSION}[/dim]",
    f"[dim]{CLI_APP_TAGLINE}[/dim]",
]

# Rich theme colours
COLOR_SUCCESS = "bold green"
COLOR_FAILURE = "bold red"
COLOR_WARNING = "bold yellow"
COLOR_INFO = "bold cyan"
COLOR_DIM = "dim"

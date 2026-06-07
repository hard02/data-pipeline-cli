# Directory Structure Guide

## Overview
This document describes the structure of the `src/` directory.

```mermaid
graph LR
    src[src/] --> anomaly[anomaly/]
    src --> api[api/]
    src --> audit[audit/]
    src --> cli[cli/]
    src --> common[common/]
    src --> governance[governance/]
    src --> ingestion[ingestion/]
    src --> lineage[lineage/]
    src --> observability[observability/]
    src --> persistence[persistence/]
    src --> pipeline[pipeline/]
    src --> reporting[reporting/]
    src --> transformation[transformation/]
    src --> validation[validation/]
```

## Directory Details

| Directory | Purpose | Key Files |
|-----------|---------|-----------|
| `anomaly/` | Anomaly detection algorithms and engines. | `engine.py`, `detectors/` |
| `api/` | FastAPI/HTTP endpoints for remote triggers. | `main.py`, `routes.py` |
| `audit/` | Audit logging and event tracking. | `engine.py`, `event.py` |
| `cli/` | CLI commands and display logic. | `main.py`, `commands/` |
| `common/` | Shared constants, config, and utils. | `config.py`, `utils.py` |
| `governance/`| Metadata and stewardship engines. | `engine.py`, `metadata.py` |
| `ingestion/` | Reading and loading data into the pipeline. | `ingestor.py`, `reader.py` |
| `lineage/` | Data lineage graph tracking. | `engine.py`, `graph.py` |
| `observability/`| Metrics, logger, and tracer. | `logger.py`, `metrics.py` |
| `persistence/`| Database repositories and ORM models. | `database.py`, `repositories.py`|
| `pipeline/` | Main pipeline orchestrator. | `orchestrator.py` |
| `reporting/` | HTML, CSV, JSON report generators. | `engine.py`, `formatters/` |
| `transformation/`| Base transforms and registries. | `engine.py`, `registry.py` |
| `validation/` | Quality, referential, schema rules. | `engine.py`, `rules/` |

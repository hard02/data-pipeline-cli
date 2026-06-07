# Module Guide

This document outlines the high-level directories and modules in the `src/` directory.

## Module Breakdown

| Module | Description | Core Files |
|---|---|---|
| `anomaly` | Detects outliers and anomalies in datasets. | `engine.py`, `detectors/*.py` |
| `api` | Exposes pipeline functionalities via REST endpoints. | `routes.py`, `main.py` |
| `audit` | Tracks system and data events for compliance. | `engine.py`, `event.py` |
| `cli` | Command-line interface definitions and commands. | `commands/*.py`, `main.py` |
| `common` | Shared utilities, constants, and configurations. | `config.py`, `utils.py` |
| `governance` | Manages metadata and stewardship rules. | `engine.py`, `stewardship.py` |
| `ingestion` | Handles reading data from external sources. | `ingestor.py`, `reader.py` |
| `lineage` | Tracks data origin and transformations. | `tracker.py`, `graph.py` |
| `observability` | Logging, metrics, and tracing. | `logger.py`, `metrics.py`, `tracer.py` |
| `persistence` | Database operations and repositories. | `database.py`, `repositories.py` |
| `pipeline` | Orchestrates the execution of pipeline phases. | `orchestrator.py` |
| `reporting` | Generates formatted reports. | `engine.py`, `formatters/*.py` |
| `transformation`| Applies data manipulation rules. | `engine.py`, `transforms/*.py` |
| `validation` | Enforces data quality and schema rules. | `engine.py`, `rules/*.py` |

## Module Interactions

```mermaid
sequenceDiagram
    participant Orchestrator
    participant Ingestor
    participant Validator
    participant Transformer
    
    Orchestrator->>Ingestor: ingest_data()
    Ingestor-->>Orchestrator: raw_data
    Orchestrator->>Validator: validate(raw_data)
    Validator-->>Orchestrator: validation_results
    Orchestrator->>Transformer: apply_transforms(raw_data)
    Transformer-->>Orchestrator: transformed_data
```

# Capability Overview

## Core Capabilities
DataPipeline CLI boasts a rich set of capabilities designed for full-lifecycle data management.

| Capability | Module | Description |
|---|---|---|
| Data Ingestion | `ingest.py` | Connect to and pull data from various sources seamlessly. |
| Transformation | `transform.py` | Apply robust business logic and reshaping to raw data. |
| Quality Validation | `validate.py` | Assert data quality constraints before downstream consumption. |
| Pipeline Execution | `pipeline_run.py` | Orchestrate end-to-end jobs reliably. |
| Anomaly Detection | `anomaly_detect.py` | Use advanced algorithms to identify data outliers. |
| Auditing & Governance | `audit.py`, `governance.py` | Maintain compliance and security standards. |
| Data Lineage | `lineage.py` | Track data movement from source to destination. |
| Reporting | `report.py` | Generate actionable insights on pipeline performance. |

```mermaid
graph LR
    subgraph Operations
        I(Ingest) --> T(Transform)
        T --> V(Validate)
    end
    subgraph Intelligence
        V --> A(Anomaly Detect)
        A --> R(Reporting)
    end
    subgraph Governance
        G(Governance) -.-> I
        G -.-> T
        L(Lineage) -.-> T
        L -.-> V
    end
```

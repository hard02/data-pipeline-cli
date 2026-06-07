# Metadata Guide

## Overview
Metadata is a critical component of the DataPipeline CLI, ensuring datasets are properly described, tracked, and governed.

## Metadata Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Discovered: Ingestion
    Discovered --> Validated: Validation
    Validated --> Enriched: Transformation
    Enriched --> Archived: Data Lifecycle Policy
    Archived --> [*]
```

## Metadata Categories

| Category | Description | Examples |
|----------|-------------|----------|
| **Technical** | Structural definition of the data. | Schemas, data types, file formats. |
| **Operational** | Execution and pipeline metrics. | Row counts, execution times, success rates. |
| **Business** | Business context and ownership. | Data steward, domain, classification (e.g., PII). |

## Metadata Storage
Metadata is stored in a lightweight SQLite database locally or exported to a centralized metastore when configured.

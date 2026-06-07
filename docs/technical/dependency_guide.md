# Dependency Guide

## Internal Dependencies

The internal dependencies follow a strict hierarchical structure to avoid circular imports.

```mermaid
graph LR
    A[CLI] --> B[Pipeline Orchestrator]
    A --> C[API]
    B --> D[Transformation]
    B --> E[Validation]
    B --> F[Ingestion]
    B --> G[Reporting]
    
    D --> H[Lineage]
    E --> I[Audit]
    E --> J[Anomaly]
    F --> K[Persistence]
    
    subgraph Core Utilities
        L[Common]
        M[Observability]
    end
    
    B -.-> L
    B -.-> M
```

## External Dependencies (Assumed)

| Package | Purpose | Category |
|---|---|---|
| `pydantic` | Data validation and settings management | Core |
| `fastapi` | API serving | API |
| `click` | CLI framework | CLI |
| `pandas` / `polars`| Data manipulation | Data Processing |
| `sqlalchemy` | Database ORM | Persistence |
| `pytest` | Testing framework | Testing |

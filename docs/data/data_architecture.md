# Data Architecture

## Overview
The Data Architecture of the DataPipeline system focuses on modular processing, ensuring strict governance and comprehensive lineage tracking.

## Architecture Diagram

```mermaid
graph LR
    subgraph Sources
        CSV[CSV Files]
        DB[Databases]
    end
    
    subgraph Pipeline
        I[Ingestion Layer]
        V[Validation Layer]
        T[Transformation Layer]
    end
    
    subgraph Storage
        L[Local Cache]
        D[Data Warehouse]
    end
    
    subgraph Control_Plane
        Gov[Governance]
        Lin[Lineage]
        Aud[Audit]
    end

    Sources --> I
    I --> V
    V --> T
    T --> Storage
    
    I -.-> Gov
    V -.-> Gov
    T -.-> Lin
    Storage -.-> Aud
```

## Storage Layers

| Layer | Purpose | Format |
|-------|---------|--------|
| Raw | Unaltered ingested data | Parquet / CSV |
| Validated | Cleaned and validated data | Parquet |
| Transformed | Business-ready data | Parquet / RDBMS |
| Audit Logs | Immutable logs of all actions | JSON / DB |

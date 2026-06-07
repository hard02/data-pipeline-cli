# Behavior Specification

## Overview
This specification details the expected behavior of the DataPipeline CLI during typical execution paths.

## System Workflows

### End-to-End Pipeline

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Pipeline
    participant Ingestion
    participant Transformation
    participant Lineage
    
    User->>CLI: datapipeline pipeline-run data.csv
    CLI->>Pipeline: start workflow
    Pipeline->>Ingestion: ingest(data.csv)
    Ingestion-->>Pipeline: success
    Pipeline->>Transformation: apply_rules()
    Transformation-->>Pipeline: success
    Pipeline->>Lineage: update_graph()
    Lineage-->>Pipeline: success
    Pipeline-->>CLI: completed
    CLI-->>User: Pipeline execution successful
```

## Error Handling

| Error Condition | Expected Behavior |
|-----------------|-------------------|
| Missing config file | Display warning and fall back to default settings |
| Invalid CSV schema | Stop execution and report validation error |
| Policy violation | Halt execution, log audit event, and display error |
| Connection failure | Retry 3 times, then abort with fatal error |

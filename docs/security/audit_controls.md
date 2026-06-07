# Audit Controls

## Audit Engine

The Audit Engine records all configuration changes and pipeline executions.

```mermaid
sequenceDiagram
    participant CLI
    participant Orchestrator
    participant AuditEngine
    participant Database

    CLI->>Orchestrator: Run Pipeline
    Orchestrator->>AuditEngine: Emit Start Event
    AuditEngine->>Database: Save Event
    Orchestrator->>AuditEngine: Emit End Event
    AuditEngine->>Database: Save Event
```

## Audit Events

| Event Type | Description | Tracked By |
|------------|-------------|------------|
| `PIPELINE_START` | Indicates pipeline execution started. | `src/audit/event.py` |
| `PIPELINE_FAIL` | Indicates an error during execution. | `src/audit/event.py` |
| `RULE_FAIL` | A validation rule failed. | `src/audit/event.py` |

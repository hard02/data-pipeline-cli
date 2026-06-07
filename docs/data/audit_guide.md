# Audit Guide

## Overview
The Audit module provides an immutable trail of all actions performed by the DataPipeline CLI. This is necessary for compliance and security monitoring.

## Audit Log Structure

| Field | Type | Description |
|-------|------|-------------|
| `timestamp` | UTC DateTime | When the event occurred. |
| `actor` | String | User or system triggering the event. |
| `action` | String | The command or operation executed. |
| `resource`| String | The file, database, or API affected. |
| `status` | String | SUCCESS or FAILURE. |

## Audit Process Flow

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant AuditLogger
    participant Storage
    
    User->>CLI: Run Command
    CLI->>AuditLogger: Log start event
    AuditLogger->>Storage: Save event
    CLI->>CLI: Execute logic
    CLI->>AuditLogger: Log end event
    AuditLogger->>Storage: Save event
    CLI-->>User: Return result
```

## Reviewing Logs
Audit logs can be reviewed using the CLI:
`datapipeline audit show --last 24h`

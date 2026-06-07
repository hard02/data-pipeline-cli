# Governance Guide

## Overview
Data Governance ensures data quality, security, and compliance. The DataPipeline CLI enforces policies at every stage of the pipeline.

## Policy Enforcement Points

| Stage | Policy Check | Action on Failure |
|-------|--------------|-------------------|
| **Ingestion** | Allowed sources, File size limits | Reject ingestion |
| **Validation** | PII detection, Schema adherence | Mask data / Quarantine record |
| **Transformation**| Masking rules, Business logic validation | Fail transformation step |

## Governance Workflow

```mermaid
flowchart TD
    A[Data Ingested] --> B{Is PII Present?}
    B -- Yes --> C[Apply Masking Policy]
    B -- No --> D[Proceed to Validation]
    C --> D
    D --> E{Meets Quality SLA?}
    E -- Yes --> F[Approve for Transformation]
    E -- No --> G[Quarantine Data]
    G --> H[Alert Data Steward]
```

## Supported Policies
- **Data Masking:** Redact sensitive information like emails and SSNs.
- **Retention:** Define how long data should be kept in the raw zone.
- **Access Control:** Log all read/write operations for audit.

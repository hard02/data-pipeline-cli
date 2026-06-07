# Data Protection Overview

## PII Masking and Encryption

```mermaid
flowchart LR
    RawData[Raw Data] --> Ingestion
    Ingestion --> PII_Masking[PII Masking Transform]
    PII_Masking --> SecureStorage[Encrypted Persistence]
```

## Transforms for Data Protection

| Transform Type | File Location | Description |
|----------------|---------------|-------------|
| Column Masking | `src/transformation/transforms/column_transforms.py` | Masks specific PII columns (e.g., SSN, Email). |
| Value Hashing | `src/transformation/transforms/value_transforms.py` | Hashes values to prevent clear-text storage. |

## Persistence Security
All database connections managed in `src/persistence/database.py` must use TLS/SSL strings.

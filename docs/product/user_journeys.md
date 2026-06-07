# User Journeys

## Journey: Onboarding a New Data Source
1. **Data Engineer** uses `ingest` to connect to the new database.
2. **Data Engineer** creates a `transform` job to clean the raw data.
3. **Data Steward** runs `governance` commands to tag PII data.
4. **Data Engineer** schedules the `pipeline_run`.

```mermaid
sequenceDiagram
    actor Engineer
    actor Steward
    participant CLI
    Engineer->>CLI: data-cli ingest
    CLI-->>Engineer: Data loaded
    Engineer->>CLI: data-cli transform
    CLI-->>Engineer: Data cleaned
    Steward->>CLI: data-cli governance --tag-pii
    CLI-->>Steward: PII tagged securely
    Engineer->>CLI: data-cli pipeline run
```

## Journey: Investigating Data Quality Issues
| Step | Action | Persona |
|---|---|---|
| 1 | Receive alert from reporting tool. | SRE / Data Engineer |
| 2 | Run `anomaly detect` on the dataset. | Data Scientist |
| 3 | Run `lineage` to trace the source of the anomaly. | Data Engineer |
| 4 | Update `validate` rules to prevent future occurrences. | Data Engineer |

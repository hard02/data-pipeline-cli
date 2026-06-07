# Pipeline Operations Runbook

This runbook describes common operational procedures for managing the DataPipeline CLI.

## Daily Operations

### Triggering a Manual Pipeline Run

To execute an end-to-end pipeline run manually:

```bash
data-pipeline run --source s3://bucket/data --destination postgres://db/table
```

### Generating Reports

Generate a data quality report for yesterday's batch:

```bash
data-pipeline report generate --type quality --date yesterday --format html
```

## Maintenance Operations

### Archiving Old Audit Logs

Audit logs should be archived monthly to prevent database bloat:

```bash
data-pipeline audit archive --before "30 days ago" --output /var/archive/audit/
```

### Updating Validation Rules

When schema or business rules change, update the validation engine cache:

```bash
data-pipeline validate reload-rules
```

## Emergency Response

### Rollback a Transformation

If a transformation corrupts downstream data, use the lineage tracker to revert:

```bash
data-pipeline lineage revert --transaction-id <TX_ID>
```

### Service Restart

If the API or pipeline hangs:

```bash
# Gracefully shutdown
data-pipeline stop

# Clear locks
data-pipeline governance clear-locks

# Restart
data-pipeline start
```

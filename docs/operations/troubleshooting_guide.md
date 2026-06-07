# Troubleshooting Guide

## Common Issues & Resolutions

| Symptom | Probable Cause | Resolution |
|---|---|---|
| **Pipeline fails at ingestion** | Source unreachable or credential expiration | Verify source URI and test credentials manually using `data-pipeline ingest test-connection`. |
| **Out of Memory (OOM) Errors** | `BATCH_SIZE` is too large for the host RAM | Decrease `BATCH_SIZE` in `config.yaml` or allocate more memory to the container. |
| **Validation Rules failing unexpectedly** | Schema definitions are out of sync | Run `data-pipeline validate reload-rules`. Verify the rule definitions in `src/validation/rules/`. |
| **API returns 503 Service Unavailable** | Database connection pool exhausted | Check `DB_MAX_CONNECTIONS`. Restart the API using `data-pipeline api restart`. |

## Debugging

### Enabling Debug Logs

Set the `LOG_LEVEL` environment variable to `DEBUG` to increase log verbosity:

```bash
export LOG_LEVEL=DEBUG
data-pipeline run ...
```

### Inspecting Traces

If a specific transformation step is failing, inspect the local observability traces:

```bash
cat /var/log/data-pipeline/traces.log | grep <TRANSACTION_ID>
```

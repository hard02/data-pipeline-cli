# Monitoring Guide

## Overview

The DataPipeline CLI emits metrics and logs that can be captured by standard observability tools like Prometheus, Grafana, and ELK stack. The primary implementations are in the `src/observability/` module.

## Key Metrics

| Metric Name | Type | Description |
|---|---|---|
| `pipeline_run_duration_seconds` | Histogram | Time taken to complete a full pipeline run. |
| `records_ingested_total` | Counter | Number of records read from the source. |
| `validation_failures_total` | Counter | Number of records failing quality or schema validation. |
| `active_db_connections` | Gauge | Current number of active database connections. |

## Log Aggregation

Logs are written to standard out (`stdout`) and a rolling file appender by default.

**Log Format (JSON):**
```json
{
  "timestamp": "2026-06-07T12:00:00Z",
  "level": "INFO",
  "module": "pipeline.orchestrator",
  "message": "Pipeline run started",
  "run_id": "req-12345"
}
```

## Alerting Thresholds

We recommend setting up alerts for the following conditions:
- `validation_failures_total` > 5% of `records_ingested_total` over a 1-hour window.
- `pipeline_run_duration_seconds` > 90th percentile historical baseline.
- `active_db_connections` reaching 90% of max pool size.

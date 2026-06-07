# Command Reference

## Global Options

| Option | Description |
|--------|-------------|
| `--config`, `-c` | Path to pipeline configuration YAML. |
| `--output-dir`, `-o` | Override output directory for reports. |
| `--verbose`, `-v` | Enable verbose logging to console. |
| `--no-banner` | Suppress the startup banner. |
| `--help`, `-h` | Show help message and exit. |

## Subcommands

| Command | Description |
|---------|-------------|
| `ingest` | Ingests data from a source (e.g., CSV file). |
| `validate` | Validates data against predefined schemas. |
| `transform` | Applies transformations to the ingested data. |
| `anomaly-detect` | Scans for statistical anomalies. |
| `governance` | Enforces enterprise data governance policies. |
| `lineage` | Tracks and displays data lineage. |
| `audit` | Generates audit trails for pipeline activities. |
| `report` | Generates data quality and execution reports. |
| `pipeline-run` | Executes an end-to-end pipeline run. |

## Example Usage

```bash
# Full pipeline run with verbose output
datapipeline -v pipeline-run --config config.yaml data.csv

# Just validate a dataset
datapipeline validate data.csv
```

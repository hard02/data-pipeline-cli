# Configuration Guide

The configuration for the DataPipeline CLI is centrally managed by the `src/common/config.py` module. Configuration parameters can be supplied via environment variables, a `config.yaml` file, or CLI arguments.

## Configuration Precedence

1. CLI Arguments (Highest precedence)
2. Environment Variables
3. Configuration File (`config.yaml`)
4. Default Values (Lowest precedence)

## Common Configuration Parameters

| Category | Parameter | Description | Default |
|---|---|---|---|
| **Database** | `DB_HOST` | Database host URL | `localhost` |
| | `DB_PORT` | Database port | `5432` |
| | `DB_USER` | Database user | `admin` |
| **API** | `API_PORT` | Port for the FastAPI server | `8000` |
| **Pipeline**| `BATCH_SIZE` | Size of data batches processed | `10000` |
| | `LOG_LEVEL` | Logging verbosity (`INFO`, `DEBUG`, `ERROR`) | `INFO` |

## Example `config.yaml`

```yaml
database:
  host: "db.internal"
  port: 5432
  user: "pipeline_user"

api:
  port: 8080

pipeline:
  batch_size: 50000
  log_level: "DEBUG"
```

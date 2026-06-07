# User Personas

## Who uses DataPipeline CLI?

| Persona | Role | Primary Goal | Key Features Used |
|---|---|---|---|
| **Data Engineer** | Builder | Automate pipelines and ensure reliable execution. | `pipeline_run`, `ingest`, `transform` |
| **Data Steward** | Governor | Ensure data is compliant, secure, and traceable. | `governance`, `audit`, `lineage` |
| **Data Scientist** | Consumer | Discover high-quality, trusted data for models. | `validate`, `anomaly_detect`, `report` |
| **Operations (SRE)** | Maintainer | Monitor system health and troubleshoot failures. | `pipeline_run` (logs), `report` |

```mermaid
graph TD
    DE[Data Engineer] --> |Builds| P(Pipelines)
    DS[Data Steward] --> |Secures| P
    DSc[Data Scientist] --> |Analyzes| P
    SRE[Operations] --> |Monitors| P
```

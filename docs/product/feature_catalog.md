# Feature Catalog

| Feature Name | Command | Description |
|---|---|---|
| **Pipeline Runner** | `data-cli pipeline run` | Executes a defined sequence of data tasks. |
| **Ingestion Engine** | `data-cli ingest` | Fetches data from configured external sources. |
| **Transformation Engine** | `data-cli transform` | Applies schema mapping and data cleansing. |
| **Validation Framework** | `data-cli validate` | Checks data against predefined schema and business rules. |
| **Anomaly Detector** | `data-cli anomaly detect` | Highlights statistical outliers in datasets. |
| **Auditor** | `data-cli audit` | Scans for compliance and logs access/changes. |
| **Governance Manager** | `data-cli governance` | Manages policies, access controls, and classifications. |
| **Lineage Tracker** | `data-cli lineage` | Maps the journey of data points across transformations. |
| **Reporter** | `data-cli report` | Summarizes pipeline metrics and data quality scores. |

```mermaid
mindmap
  root((DataPipeline CLI))
    Execution
      Pipeline Runner
    Data Movement
      Ingestion Engine
      Transformation Engine
    Quality
      Validation Framework
      Anomaly Detector
    Oversight
      Auditor
      Governance Manager
      Lineage Tracker
      Reporter
```

# Use Cases

## Overview of Key Use Cases

| Use Case | Description | Business Value |
|---|---|---|
| **Automated ETL Operations** | Replacing fragmented scripts with a unified CLI pipeline execution. | Reduces maintenance cost and execution failures. |
| **Continuous Data Auditing** | Running daily audits on critical financial data tables. | Ensures regulatory compliance (e.g., GDPR, SOX). |
| **Predictive Data Quality** | Catching anomalies before they reach BI dashboards. | Increases trust in data analytics and reports. |

```mermaid
graph LR
    subgraph Automated ETL
        A(Raw Data) --> B(DataPipeline CLI)
        B --> C(Clean Data Warehouse)
    end
    subgraph Compliance
        D(Auditor) --> E(DataPipeline CLI: Audit)
        E --> F(Compliance Report)
    end
```

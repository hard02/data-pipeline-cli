# Lineage Guide

## Overview
Data Lineage tracks the origin, movement, and transformation of data over time. It is crucial for root cause analysis and regulatory compliance.

## Lineage Granularity

| Level | Description | Use Case |
|-------|-------------|----------|
| **Dataset Level** | Tracks which table/file populated another. | High-level impact analysis. |
| **Column Level** | Tracks how a specific field was derived. | Debugging data anomalies. |
| **Execution Level** | Links lineage to a specific pipeline run. | Auditing pipeline runs. |

## Lineage Graph Example

```mermaid
graph TD
    A[raw_customers.csv] -->|ingest| B(stg_customers)
    C[raw_orders.csv] -->|ingest| D(stg_orders)
    B -->|join| E(dim_customers)
    D -->|join| F(fact_orders)
    E --> G{Reporting View}
    F --> G
```

## Accessing Lineage
Lineage information can be exported via the CLI using:
`datapipeline lineage export --format json`

# Data Dictionary

## Overview
This document defines the core metadata entities used by the DataPipeline CLI.

## Core Entities

### PipelineExecution

| Field Name | Data Type | Description |
|------------|-----------|-------------|
| `execution_id` | UUID | Unique identifier for a pipeline run. |
| `start_time` | Timestamp | Execution start time. |
| `end_time` | Timestamp | Execution end time. |
| `status` | Enum | Status (e.g., SUCCESS, FAILED, RUNNING). |

### DatasetMetadata

| Field Name | Data Type | Description |
|------------|-----------|-------------|
| `dataset_id` | String | Unique identifier for the dataset. |
| `schema_version` | Integer | Version of the applied schema. |
| `row_count` | Integer | Number of rows processed. |
| `owner` | String | Email/ID of the data owner. |

### AnomalyReport

| Field Name | Data Type | Description |
|------------|-----------|-------------|
| `report_id` | UUID | Unique identifier for the anomaly report. |
| `dataset_id` | String | Dataset ID associated with the anomaly. |
| `severity` | Enum | Severity level (LOW, MEDIUM, HIGH, CRITICAL). |
| `description` | Text | Description of the anomaly detected. |

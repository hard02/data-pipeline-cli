# Component Guide

This guide details the specific components within each module.

## Core Components

### 1. Ingestion Engine
- **`Ingestor` (`src/ingestion/ingestor.py`)**: Responsible for connecting to sources and loading data.
- **`Reader` (`src/ingestion/reader.py`)**: Adapts various formats (CSV, JSON, Parquet) into a uniform internal structure.

### 2. Validation Engine
- **`Engine` (`src/validation/engine.py`)**: Executes rules against datasets.
- **`Rules` (`src/validation/rules/`)**: Contains implementations for `QualityRules`, `SchemaRules`, and `ReferentialRules` derived from `BaseRule`.

### 3. Transformation Engine
- **`Registry` (`src/transformation/registry.py`)**: Dynamically registers transformation logic.
- **`Transforms` (`src/transformation/transforms/`)**: Contains implementations like `ValueTransforms` and `ColumnTransforms`.

### 4. Reporting Engine
- **`Generators` (`src/reporting/generators/`)**: Produces domain-specific reports (e.g., `quality_report.py`, `lineage_report.py`).
- **`Formatters` (`src/reporting/formatters/`)**: Converts reports into specific formats (HTML, Markdown, CSV, JSON).

## Component Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Ingestion
    Ingestion --> Validation
    Validation --> Transformation : Success
    Validation --> ErrorHandling : Failure
    Transformation --> Reporting
    Reporting --> [*]
```

# Architecture Guide

## Overview

The DataPipeline CLI is a modular, event-driven architecture designed to manage data operations including ingestion, validation, transformation, and reporting. The application is centered around a robust `pipeline/orchestrator.py` which coordinates the execution flow among various domain-specific modules.

## High-Level Architecture

```mermaid
graph TD
    CLI[CLI Layer] --> API[API / Routes]
    CLI --> Pipeline[Pipeline Orchestrator]
    API --> Pipeline
    Pipeline --> Ingestion[Ingestion Module]
    Pipeline --> Validation[Validation Engine]
    Pipeline --> Transformation[Transformation Engine]
    Pipeline --> Reporting[Reporting Engine]
    
    Ingestion --> Persistence[(Persistence / DB)]
    Validation --> Audit[Audit Engine]
    Transformation --> Lineage[Lineage Tracker]
    
    Reporting --> Formatter[Formatters: HTML, Markdown, CSV, JSON]
    
    subgraph Observability
        Metrics
        Logger
        Tracer
    end
    
    Pipeline -.-> Observability
```

## Core Principles
- **Modularity:** The system is divided into clear functional boundaries (e.g., `anomaly`, `governance`, `lineage`).
- **Observability:** Built-in tracing, logging, and metrics aggregation.
- **Extensibility:** The `registry.py` pattern in validation and transformation allows for seamless addition of new rules and transforms.

# Visual Architecture Package

## 1. System Architecture Diagram
```mermaid
graph TD
    CLI --> Orchestrator
    API --> Orchestrator
    Orchestrator --> SQLite
```

## 2. Data Flow Diagram
```mermaid
graph LR
    CSV --> Ingestion --> Validation --> Transformation --> Output
```

## 3. Governance Model
```mermaid
stateDiagram-v2
    Draft --> Active
    Active --> Archived
    Active --> Deprecated
    Deprecated --> Deleted
```

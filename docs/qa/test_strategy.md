# QA Test Strategy

## Overview

```mermaid
graph TD
    StaticAnalysis[Static Analysis - Flake8, MyPy] --> UnitTests
    UnitTests[Unit Tests - Pytest] --> IntegrationTests
    IntegrationTests[Integration Tests - API, DB] --> E2E
    E2E[End-to-End CLI Tests] --> QualityReports
```

## Strategy Matrix

| Test Level | Scope | Responsibility |
|------------|-------|----------------|
| Unit | Individual engines and rules | Developers |
| Integration| Module interaction (e.g., Ingestion + Transformation) | Developers/QA |
| System | CLI commands in `src/cli/commands/` | QA |

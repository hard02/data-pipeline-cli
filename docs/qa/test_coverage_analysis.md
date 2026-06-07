# Test Coverage Analysis

## Current Coverage Target

We aim for **85%** overall coverage.

```mermaid
pie title Coverage Targets
    "Covered Code" : 85
    "Uncovered Edge Cases" : 15
```

## Coverage by Module

| Module | Target | Current Status | Notes |
|--------|--------|----------------|-------|
| `cli/` | 80% | Healthy | Harder to mock TTY. |
| `validation/` | 95% | Healthy | Core business logic must be fully tested. |
| `transformation/`| 90% | Healthy | Pure functions, easy to test. |
| `observability/`| 70% | Acceptable | Third-party integrations mostly. |

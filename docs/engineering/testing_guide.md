# Testing Guide

## Testing Framework
We use `pytest` for all unit and integration testing.

```mermaid
pie title "Testing Pyramid"
    "Unit Tests" : 70
    "Integration Tests" : 20
    "E2E Tests" : 10
```

## Running Tests
Run tests with coverage:
`pytest --cov=src tests/`

## Mocking
Use `unittest.mock` for mocking persistence layers and external APIs.

| Mocking Scenario | Tool/Module |
|------------------|-------------|
| Database | `pytest-postgresql` or Mock Repositories |
| External API | `responses` or `unittest.mock.patch` |
| System Time | `freezegun` |

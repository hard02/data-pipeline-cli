# Technical Debt Register

| ID | Area | Severity | Impact | Recommendation |
| -- | ---- | -------- | ------ | -------------- |
| TD-01 | Persistence | High | Blocks API scaling | Migrate from SQLite to PostgreSQL |
| TD-02 | Processing | Medium | Memory limits | Replace pandas with PySpark/DuckDB |
| TD-03 | API | Medium | Security | Implement JWT authentication |
| TD-04 | Observability | Low | Debugging | Add distributed tracing (Jaeger) |

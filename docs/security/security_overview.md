# Security Overview

## Security Architecture

```mermaid
graph TD
    User --> CLI
    CLI --> Auth[Authentication]
    Auth --> API
    API --> Governance
    API --> Audit
    Governance --> PolicyCheck
    PolicyCheck --> Pipeline
```

## Key Focus Areas

| Area | Implementation in Code |
|------|------------------------|
| **Audit Logging** | Handled by `src/audit/engine.py` capturing `AuditEvents`. |
| **Data Governance**| Enforced by `src/governance/engine.py`. |
| **Secret Management**| Passed via environment variables and loaded in `src/common/config.py`. |
| **Lineage Tracking**| Immutable logs in `src/lineage/tracker.py`. |

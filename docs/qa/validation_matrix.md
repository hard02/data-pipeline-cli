# Validation Matrix

## Quality Rules Overview

The `src/validation/` module contains various rule sets.

```mermaid
graph LR
    ValidationEngine[Validation Engine] --> SchemaRules
    ValidationEngine --> QualityRules
    ValidationEngine --> ReferentialRules
```

## Rules Matrix

| Rule Name | File Location | Purpose | Severity |
|-----------|---------------|---------|----------|
| Schema Match | `src/validation/rules/schema_rules.py` | Checks column types and schema conformity. | HIGH |
| Null Check | `src/validation/rules/quality_rules.py` | Identifies missing values. | MEDIUM |
| Outlier Check | `src/validation/rules/quality_rules.py` | Flags anomalous values using statistical methods. | LOW |
| FK Constraint | `src/validation/rules/referential_rules.py`| Validates foreign keys. | HIGH |

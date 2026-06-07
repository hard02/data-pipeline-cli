"""
DataPipeline CLI — Validation Rules Subpackage

Exposes all built-in rule classes for direct import when needed.
"""

from __future__ import annotations

from src.validation.rules.base_rule import BaseValidationRule
from src.validation.rules.quality_rules import (
    NotNullRule,
    PatternMatchRule,
    RangeCheckRule,
    UniqueRule,
)
from src.validation.rules.referential_rules import ForeignKeyRule
from src.validation.rules.schema_rules import (
    ColumnOrderRule,
    DataTypeRule,
    RequiredColumnsRule,
)

__all__ = [
    "BaseValidationRule",
    "ColumnOrderRule",
    "DataTypeRule",
    "ForeignKeyRule",
    "NotNullRule",
    "PatternMatchRule",
    "RangeCheckRule",
    "RequiredColumnsRule",
    "UniqueRule",
]

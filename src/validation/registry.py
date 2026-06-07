"""
DataPipeline CLI — Validation Rule Registry

Provides a central registry for all built-in and user-registered validation
rules. Rules are stored as classes (not instances) and instantiated on demand,
keeping the registry stateless.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.validation.rules.base_rule import BaseValidationRule

if TYPE_CHECKING:
    pass


class RuleRegistry:
    """Central catalogue of all available validation rule classes.

    The registry maps *snake_case rule names* to their implementing classes.
    Rules are instantiated lazily on each call to :meth:`get`, guaranteeing
    that every caller receives an independent, stateless instance.

    Built-in rules are registered automatically when this module is imported.

    Example usage::

        rule = RuleRegistry.get("not_null")
        result = rule.validate(df, schema, config)

        RuleRegistry.register("my_custom_rule", MyCustomRule)
    """

    _registry: dict[str, type[BaseValidationRule]] = {}

    # ------------------------------------------------------------------
    # Class-level API
    # ------------------------------------------------------------------

    @classmethod
    def register(
        cls,
        name: str,
        rule_class: type[BaseValidationRule],
    ) -> None:
        """Register a validation rule class under the given name.

        Args:
            name: Unique snake_case identifier for the rule. Must not be
                empty. Existing registrations are silently overwritten.
            rule_class: Concrete subclass of
                :class:`~src.validation.rules.base_rule.BaseValidationRule`.

        Raises:
            TypeError: If ``rule_class`` does not subclass
                :class:`BaseValidationRule`.
            ValueError: If ``name`` is empty.
        """
        if not name:
            raise ValueError("Rule name must be a non-empty string.")
        if not (isinstance(rule_class, type) and issubclass(rule_class, BaseValidationRule)):
            raise TypeError(
                f"'{rule_class}' must be a subclass of BaseValidationRule."
            )
        cls._registry[name] = rule_class

    @classmethod
    def get(cls, name: str) -> BaseValidationRule:
        """Retrieve a fresh rule instance by name.

        Args:
            name: The registered snake_case rule name.

        Returns:
            A new instance of the corresponding rule class.

        Raises:
            KeyError: If no rule with the given name is registered.
        """
        if name not in cls._registry:
            available = ", ".join(sorted(cls._registry.keys()))
            raise KeyError(
                f"Validation rule '{name}' is not registered. "
                f"Available rules: [{available}]"
            )
        return cls._registry[name]()

    @classmethod
    def list_rules(cls) -> list[str]:
        """Return a sorted list of all registered rule names.

        Returns:
            Alphabetically sorted list of rule name strings.
        """
        return sorted(cls._registry.keys())

    @classmethod
    def has_rule(cls, name: str) -> bool:
        """Return True if the rule name is registered.

        Args:
            name: Rule name to query.

        Returns:
            Boolean indicating registration status.
        """
        return name in cls._registry

    @classmethod
    def unregister(cls, name: str) -> None:
        """Remove a rule from the registry (primarily useful in tests).

        Args:
            name: Name of the rule to remove. Silent if not registered.
        """
        cls._registry.pop(name, None)

    @classmethod
    def clear(cls) -> None:
        """Remove all registrations (primarily useful in tests)."""
        cls._registry.clear()


# ---------------------------------------------------------------------------
# Auto-registration of all built-in rules
# ---------------------------------------------------------------------------

def _register_builtin_rules() -> None:
    """Register all built-in validation rules.

    This function is called once at module import time. It imports each rule
    module here (not at top-level) to avoid circular dependencies.
    """
    from src.validation.rules.schema_rules import (
        ColumnOrderRule,
        DataTypeRule,
        RequiredColumnsRule,
    )
    from src.validation.rules.quality_rules import (
        NotNullRule,
        PatternMatchRule,
        RangeCheckRule,
        UniqueRule,
    )
    from src.validation.rules.referential_rules import ForeignKeyRule

    _builtin_rules: list[type[BaseValidationRule]] = [
        # Schema rules
        RequiredColumnsRule,
        DataTypeRule,
        ColumnOrderRule,
        # Quality rules
        NotNullRule,
        UniqueRule,
        PatternMatchRule,
        RangeCheckRule,
        # Referential rules
        ForeignKeyRule,
    ]

    for rule_cls in _builtin_rules:
        # Instantiate temporarily to read rule_name property
        instance = rule_cls()
        RuleRegistry.register(instance.rule_name, rule_cls)


# Run auto-registration on import
_register_builtin_rules()

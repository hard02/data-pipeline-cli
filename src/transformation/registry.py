"""
DataPipeline CLI — Transform Registry

A singleton registry mapping ``transform_name`` strings to concrete
:class:`~src.transformation.transforms.base_transform.BaseTransform` classes.

All built-in transforms are auto-registered on import.  Third-party plugins
can register themselves via :meth:`TransformRegistry.register`.
"""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING, Any

from src.common.exceptions import TransformationError, UnknownTransformError

if TYPE_CHECKING:
    from src.transformation.transforms.base_transform import BaseTransform


class TransformRegistry:
    """Thread-safe registry of available data transformation plugins.

    The registry stores transform **classes** (not instances).  A fresh
    instance is constructed for each ``apply`` call to ensure statelessness.

    Usage::

        registry = TransformRegistry.get_instance()
        transform_cls = registry.get("rename_column")
        result_df = transform_cls().apply(df, params, logger)
    """

    _instance: TransformRegistry | None = None
    _lock: threading.Lock = threading.Lock()

    def __init__(self) -> None:
        self._transforms: dict[str, type[BaseTransform]] = {}

    # ------------------------------------------------------------------
    # Singleton accessor
    # ------------------------------------------------------------------

    @classmethod
    def get_instance(cls) -> TransformRegistry:
        """Return the application-wide singleton registry.

        The singleton is initialised with all built-in transforms on first
        call (thread-safe).

        Returns:
            The global :class:`TransformRegistry` instance.
        """
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    instance = cls()
                    instance._register_builtins()
                    cls._instance = instance
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Reset the singleton — intended for use in tests only."""
        with cls._lock:
            cls._instance = None

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(self, transform_cls: type[BaseTransform]) -> type[BaseTransform]:
        """Register a transform class under its ``transform_name``.

        Can be used as a class decorator::

            @TransformRegistry.get_instance().register
            class MyTransform(BaseTransform):
                ...

        Args:
            transform_cls: A concrete subclass of :class:`BaseTransform`.

        Returns:
            The class unchanged (so it can be used as a decorator).

        Raises:
            TransformationError: If the name is already registered by a
                **different** class.
        """
        instance = transform_cls()
        name = instance.transform_name
        if name in self._transforms and self._transforms[name] is not transform_cls:
            raise TransformationError(
                f"Transform '{name}' is already registered by "
                f"'{self._transforms[name].__name__}'. "
                f"Cannot re-register with '{transform_cls.__name__}'.",
                transform_name=name,
            )
        self._transforms[name] = transform_cls
        return transform_cls

    # ------------------------------------------------------------------
    # Lookup
    # ------------------------------------------------------------------

    def get(self, name: str) -> type[BaseTransform]:
        """Return the transform class for a given name.

        Args:
            name: Registered transform name.

        Returns:
            The corresponding :class:`BaseTransform` subclass.

        Raises:
            UnknownTransformError: If the name is not registered.
        """
        if name not in self._transforms:
            raise UnknownTransformError(name)
        return self._transforms[name]

    def has(self, name: str) -> bool:
        """Return ``True`` if the transform name is registered.

        Args:
            name: Transform name to check.

        Returns:
            Whether the transform is registered.
        """
        return name in self._transforms

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------

    def list_transforms(self) -> list[dict[str, Any]]:
        """Return metadata about all registered transforms.

        Returns:
            List of dicts with ``name`` and ``description`` keys, sorted
            alphabetically by name.
        """
        result = []
        for name, cls in sorted(self._transforms.items()):
            inst = cls()
            result.append({
                "name": name,
                "description": inst.description,
                "class": cls.__name__,
            })
        return result

    def names(self) -> list[str]:
        """Return sorted list of all registered transform names.

        Returns:
            Alphabetically sorted transform names.
        """
        return sorted(self._transforms.keys())

    def __len__(self) -> int:
        return len(self._transforms)

    def __repr__(self) -> str:
        return f"TransformRegistry(registered={self.names()})"

    # ------------------------------------------------------------------
    # Built-in registration
    # ------------------------------------------------------------------

    def _register_builtins(self) -> None:
        """Import and register all built-in transforms.

        This is called once during singleton initialisation so that callers
        don't need to import transform modules manually.
        """
        from src.transformation.transforms.column_transforms import (
            DerivedFieldTransform,
            DropColumnTransform,
            RenameColumnTransform,
            TypeConversionTransform,
        )
        from src.transformation.transforms.value_transforms import (
            FillNullTransform,
            FilterRowsTransform,
            StandardizeTransform,
        )

        builtins: list[type[BaseTransform]] = [
            RenameColumnTransform,
            DropColumnTransform,
            TypeConversionTransform,
            DerivedFieldTransform,
            StandardizeTransform,
            FilterRowsTransform,
            FillNullTransform,
        ]

        for cls in builtins:
            self.register(cls)

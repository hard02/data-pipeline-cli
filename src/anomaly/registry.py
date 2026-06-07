"""
DataPipeline CLI — Anomaly Detector Registry

A singleton registry mapping ``detector_name`` strings to concrete
:class:`~src.anomaly.detectors.base_detector.BaseDetector` classes.

All built-in detectors are auto-registered on first access.  Third-party
detectors can register themselves via :meth:`AnomalyRegistry.register`.
"""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING, Any

from src.common.exceptions import AnomalyError, DetectorNotFoundError

if TYPE_CHECKING:
    from src.anomaly.detectors.base_detector import BaseDetector


class AnomalyRegistry:
    """Thread-safe registry of available anomaly detection plugins.

    The registry stores detector **classes** (not instances).  A fresh
    instance is created for each detection run to preserve statelessness.

    Usage::

        registry = AnomalyRegistry.get_instance()
        detector_cls = registry.get("zscore")
        findings = detector_cls().detect(df, config)
    """

    _instance: AnomalyRegistry | None = None
    _lock: threading.Lock = threading.Lock()

    def __init__(self) -> None:
        self._detectors: dict[str, type[BaseDetector]] = {}

    # ------------------------------------------------------------------
    # Singleton accessor
    # ------------------------------------------------------------------

    @classmethod
    def get_instance(cls) -> AnomalyRegistry:
        """Return the application-wide singleton registry.

        The singleton is initialised with all built-in detectors on first
        call (thread-safe).

        Returns:
            The global :class:`AnomalyRegistry` instance.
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

    def register(self, detector_cls: type[BaseDetector]) -> type[BaseDetector]:
        """Register a detector class under its ``detector_name``.

        Can be used as a class decorator::

            @AnomalyRegistry.get_instance().register
            class MyDetector(BaseDetector):
                ...

        Args:
            detector_cls: A concrete subclass of :class:`BaseDetector`.

        Returns:
            The class unchanged.

        Raises:
            AnomalyError: If the name is already registered by a **different** class.
        """
        instance = detector_cls()
        name = instance.detector_name
        if name in self._detectors and self._detectors[name] is not detector_cls:
            raise AnomalyError(
                f"Detector '{name}' is already registered by "
                f"'{self._detectors[name].__name__}'. "
                f"Cannot re-register with '{detector_cls.__name__}'.",
            )
        self._detectors[name] = detector_cls
        return detector_cls

    # ------------------------------------------------------------------
    # Lookup
    # ------------------------------------------------------------------

    def get(self, name: str) -> type[BaseDetector]:
        """Return the detector class for a given name.

        Args:
            name: Registered detector name.

        Returns:
            The corresponding :class:`BaseDetector` subclass.

        Raises:
            DetectorNotFoundError: If the name is not registered.
        """
        if name not in self._detectors:
            raise DetectorNotFoundError(name)
        return self._detectors[name]

    def has(self, name: str) -> bool:
        """Return ``True`` if the detector name is registered.

        Args:
            name: Detector name to check.

        Returns:
            Whether the detector is registered.
        """
        return name in self._detectors

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------

    def list_detectors(self) -> list[dict[str, Any]]:
        """Return metadata about all registered detectors.

        Returns:
            List of dicts with ``name``, ``category``, and ``class`` keys,
            sorted alphabetically by name.
        """
        result = []
        for name, cls in sorted(self._detectors.items()):
            inst = cls()
            result.append({
                "name": name,
                "category": inst.category.value,
                "class": cls.__name__,
            })
        return result

    def names(self) -> list[str]:
        """Return sorted list of all registered detector names.

        Returns:
            Alphabetically sorted detector names.
        """
        return sorted(self._detectors.keys())

    def __len__(self) -> int:
        return len(self._detectors)

    def __repr__(self) -> str:
        return f"AnomalyRegistry(registered={self.names()})"

    # ------------------------------------------------------------------
    # Built-in registration
    # ------------------------------------------------------------------

    def _register_builtins(self) -> None:
        """Import and register all built-in detectors.

        Called once during singleton initialisation.
        """
        from src.anomaly.detectors.quality_detectors import (
            DuplicateSpikeDetector,
            NullSpikeDetector,
            VolumeAnomalyDetector,
        )
        from src.anomaly.detectors.statistical_detectors import (
            DistributionDriftDetector,
            IQRDetector,
            ZScoreDetector,
        )

        builtins: list[type[BaseDetector]] = [
            ZScoreDetector,
            IQRDetector,
            DistributionDriftDetector,
            NullSpikeDetector,
            DuplicateSpikeDetector,
            VolumeAnomalyDetector,
        ]

        for cls in builtins:
            self.register(cls)

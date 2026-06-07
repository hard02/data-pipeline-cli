"""
DataPipeline CLI — Ingestion Package

Public API for the ingestion layer.
"""

from __future__ import annotations

from src.ingestion.ingestor import DataIngestor
from src.ingestion.reader import CSVReader

__all__ = [
    "CSVReader",
    "DataIngestor",
]

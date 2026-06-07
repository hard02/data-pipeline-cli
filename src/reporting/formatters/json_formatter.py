"""
DataPipeline CLI — JSON Report Formatter

Serialises report data dictionaries to pretty-printed JSON strings.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any


class JsonFormatter:
    """Formats report data as pretty-printed JSON.

    Handles non-serialisable types (datetime, custom objects) via a
    robust default encoder so reports never fail to serialise.
    """

    def format(self, data: dict[str, Any], report_type: str) -> str:
        """Format a report data dictionary as pretty-printed JSON.

        Args:
            data: The report dictionary produced by a generator.
            report_type: One of "quality", "governance", "audit", "lineage".
                         Included in the output as a top-level field for
                         self-describing reports.

        Returns:
            Pretty-printed JSON string (indent=2, ensure_ascii=False).
        """
        output = {
            "report_type": report_type,
            **data,
        }
        return json.dumps(output, indent=2, ensure_ascii=False, default=_json_default)


def _json_default(obj: Any) -> Any:
    """JSON serialisation fallback for non-native types."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if hasattr(obj, "__dict__"):
        return obj.__dict__
    return str(obj)

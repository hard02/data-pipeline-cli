"""
DataPipeline CLI — CSV Report Formatter

Flattens report data structures into simple tabular format.
"""

from __future__ import annotations

import csv
import io
from typing import Any


class CsvFormatter:
    """Formats report data as CSV strings."""

    def format(self, data: dict[str, Any], report_type: str) -> str:
        """Format the report data to a CSV string."""
        if report_type == "quality":
            return self._format_quality(data)
        elif report_type == "governance":
            return self._format_governance(data)
        elif report_type == "audit":
            return self._format_audit(data)
        elif report_type == "lineage":
            return self._format_lineage(data)
        else:
            return self._format_generic(data)

    def _format_quality(self, data: dict[str, Any]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["rule_name", "rule_type", "passed", "severity", "failed_count", "pass_rate", "message"])
        results = data.get("rule_results", [])
        for r in results:
            writer.writerow([
                r.get("rule_name", ""),
                r.get("rule_type", ""),
                str(r.get("passed", "")),
                r.get("severity", ""),
                r.get("failed_count", 0),
                f"{r.get('pass_rate', 0.0):.4f}",
                r.get("message", ""),
            ])
        return output.getvalue()

    def _format_governance(self, data: dict[str, Any]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["property", "value"])
        for k, v in data.items():
            if isinstance(v, dict):
                for sub_k, sub_v in v.items():
                    writer.writerow([f"{k}.{sub_k}", str(sub_v)])
            elif isinstance(v, list):
                writer.writerow([k, ", ".join(str(i) for i in v)])
            else:
                writer.writerow([k, str(v)])
        return output.getvalue()

    def _format_audit(self, data: dict[str, Any]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["timestamp", "actor", "command", "outcome", "duration_ms", "stage", "error_message"])
        events = data.get("events", [])
        for e in events:
            writer.writerow([
                e.get("timestamp", ""),
                e.get("actor", ""),
                e.get("command", ""),
                e.get("outcome", ""),
                e.get("duration_ms", ""),
                e.get("stage", ""),
                e.get("error_message", ""),
            ])
        return output.getvalue()

    def _format_lineage(self, data: dict[str, Any]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["source", "target", "operation", "executed_at"])
        edges = data.get("edges", [])
        for edge in edges:
            writer.writerow([
                edge.get("source_dataset_id", ""),
                edge.get("target_dataset_id", ""),
                edge.get("operation", ""),
                edge.get("executed_at", ""),
            ])
        return output.getvalue()

    def _format_generic(self, data: dict[str, Any]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        if not data:
            return ""
        keys = list(data.keys())
        writer.writerow(keys)
        writer.writerow([str(data[k]) for k in keys])
        return output.getvalue()

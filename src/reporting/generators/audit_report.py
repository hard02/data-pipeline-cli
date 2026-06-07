"""
DataPipeline CLI — Audit Report Generator

Builds a structured audit report dictionary from a list of AuditEvent
instances, with timeline, outcome breakdown, command statistics, and
failure details.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from src.common.models import AuditEvent


class AuditReportGenerator:
    """Generates audit report data from a list of AuditEvent instances.

    Produces aggregate statistics about pipeline runs, including outcome
    distributions, per-command breakdowns, timeline entries, and failure
    details. No external dependencies are required.
    """

    def generate(
        self,
        events: list[AuditEvent],
        correlation_id: str = "",
    ) -> dict[str, Any]:
        """Generate the audit report dictionary.

        Args:
            events: List of AuditEvent instances to analyse.
            correlation_id: Optional run identifier for context.

        Returns:
            Report dictionary with keys:
                - ``report_type``: "audit"
                - ``correlation_id``: The correlation ID if provided.
                - ``total_events``: Total number of events.
                - ``by_outcome``: Dict mapping outcome → count.
                - ``by_command``: Dict mapping command → {count, outcomes, avg_duration_ms}.
                - ``timeline``: Chronological list of event summaries.
                - ``average_duration_ms``: Mean duration across all events.
                - ``total_duration_ms``: Sum of all event durations.
                - ``failure_details``: List of dicts for failed events.
                - ``stages_seen``: Distinct stages that appeared in events.
                - ``actors_seen``: Distinct actors that appeared in events.
        """
        total = len(events)

        by_outcome: dict[str, int] = defaultdict(int)
        by_command: dict[str, dict[str, Any]] = {}
        timeline: list[dict[str, Any]] = []
        failure_details: list[dict[str, Any]] = []
        total_duration = 0.0
        stages: set[str] = set()
        actors: set[str] = set()

        # Sort events chronologically for timeline
        sorted_events = sorted(events, key=lambda e: e.timestamp)

        for evt in sorted_events:
            by_outcome[evt.outcome] += 1
            total_duration += evt.duration_ms
            if evt.stage:
                stages.add(evt.stage)
            if evt.actor:
                actors.add(evt.actor)

            # Per-command aggregation
            if evt.command not in by_command:
                by_command[evt.command] = {
                    "count": 0,
                    "outcomes": defaultdict(int),
                    "total_duration_ms": 0.0,
                    "avg_duration_ms": 0.0,
                }
            cmd_entry = by_command[evt.command]
            cmd_entry["count"] += 1
            cmd_entry["outcomes"][evt.outcome] += 1
            cmd_entry["total_duration_ms"] += evt.duration_ms

            # Timeline entry
            timeline.append({
                "event_id": evt.event_id,
                "timestamp": evt.timestamp.isoformat(),
                "command": evt.command,
                "actor": evt.actor,
                "outcome": evt.outcome,
                "stage": evt.stage,
                "duration_ms": round(evt.duration_ms, 2),
            })

            # Failure details
            if evt.outcome == "failure":
                failure_details.append({
                    "event_id": evt.event_id,
                    "timestamp": evt.timestamp.isoformat(),
                    "command": evt.command,
                    "actor": evt.actor,
                    "stage": evt.stage,
                    "error_message": evt.error_message,
                    "error_type": evt.error_type,
                    "duration_ms": round(evt.duration_ms, 2),
                    "parameters": evt.parameters,
                })

        # Compute avg_duration_ms per command
        for cmd_data in by_command.values():
            n = cmd_data["count"]
            cmd_data["avg_duration_ms"] = round(cmd_data["total_duration_ms"] / n if n else 0, 2)
            cmd_data["total_duration_ms"] = round(cmd_data["total_duration_ms"], 2)
            # Convert defaultdict to plain dict for serialisation
            cmd_data["outcomes"] = dict(cmd_data["outcomes"])

        avg_duration = total_duration / total if total > 0 else 0.0

        report: dict[str, Any] = {
            "report_type": "audit",
            "correlation_id": correlation_id,
            "total_events": total,
            "by_outcome": dict(by_outcome),
            "by_command": by_command,
            "timeline": timeline,
            "average_duration_ms": round(avg_duration, 2),
            "total_duration_ms": round(total_duration, 2),
            "failure_details": failure_details,
            "stages_seen": sorted(stages),
            "actors_seen": sorted(actors),
        }
        return report

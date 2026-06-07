"""
DataPipeline CLI — Markdown Report Formatter

Renders report dictionaries as rich, human-readable Markdown documents
with headers, tables, progress indicators, and code blocks. Each report
type has its own tailored template function.
"""

from __future__ import annotations

from typing import Any


class MarkdownFormatter:
    """Formats report data as a Markdown document.

    Dispatches to a per-report-type rendering function so that each
    report type gets a well-structured, purpose-built Markdown layout.
    Falls back to a generic tabular representation for unknown types.
    """

    def format(self, data: dict[str, Any], report_type: str) -> str:
        """Format report data as a Markdown document.

        Args:
            data: The report dictionary produced by a generator.
            report_type: One of "quality", "governance", "audit", "lineage".

        Returns:
            A Markdown string suitable for saving as a .md file.
        """
        dispatch = {
            "quality": _format_quality,
            "governance": _format_governance,
            "audit": _format_audit,
            "lineage": _format_lineage,
        }
        fn = dispatch.get(report_type, _format_generic)
        return fn(data)


# ---------------------------------------------------------------------------
# Quality Report
# ---------------------------------------------------------------------------


def _format_quality(data: dict[str, Any]) -> str:
    lines: list[str] = []
    ds = data.get("dataset_info", {})
    qs = data.get("quality_score", {})
    summary = data.get("summary", {})
    rule_results = data.get("rule_results", [])
    failed_rules = data.get("failed_rules", [])
    recs = data.get("recommendations", [])

    lines += [
        "# Data Quality Report",
        "",
        "## Dataset Information",
        "",
        f"| Field | Value |",
        f"|-------|-------|",
        f"| **Name** | {ds.get('name', 'N/A')} |",
        f"| **Dataset ID** | `{ds.get('dataset_id', 'N/A')}` |",
        f"| **Source Path** | `{ds.get('source_path', 'N/A')}` |",
        f"| **Version** | {ds.get('version', 'N/A')} |",
        f"| **Rows** | {ds.get('row_count', 0):,} |",
        f"| **Columns** | {ds.get('column_count', 0)} |",
        f"| **File Size** | {ds.get('file_size_bytes', 0):,} bytes |",
        f"| **Ingested At** | {ds.get('ingested_at', 'N/A')} |",
        "",
        "## Quality Scores",
        "",
    ]

    overall = qs.get("overall", {})
    lines += [
        f"**Overall Score: {overall.get('percentage', 0):.1f}% — {overall.get('label', '')}**",
        "",
        "| Dimension | Score | Percentage | Grade |",
        "|-----------|-------|------------|-------|",
    ]
    for dim in ("completeness", "validity", "consistency", "uniqueness"):
        d = qs.get(dim, {})
        bar = _progress_bar(d.get("score", 0))
        lines.append(
            f"| {dim.title()} | {bar} | {d.get('percentage', 0):.1f}% | {d.get('label', '')} |"
        )

    lines += [
        "",
        "## Validation Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| **Status** | {'✅ Passed' if summary.get('passed') else '❌ Failed'} |",
        f"| **Total Rules** | {summary.get('total_rules', 0)} |",
        f"| **Rules Passed** | {summary.get('rules_passed', 0)} |",
        f"| **Rules Failed** | {summary.get('rules_failed', 0)} |",
        f"| **Pass Rate** | {summary.get('pass_rate', 0):.1f}% |",
        f"| **Duration** | {summary.get('duration_ms', 0):.1f} ms |",
        "",
    ]

    if rule_results:
        lines += [
            "## Rule Results",
            "",
            "| Rule | Type | Status | Severity | Pass Rate | Failed / Total |",
            "|------|------|--------|----------|-----------|----------------|",
        ]
        for rr in rule_results:
            status = "✅" if rr.get("passed") else "❌"
            lines.append(
                f"| {rr['rule_name']} | {rr['rule_type']} | {status} | "
                f"{rr['severity']} | {rr.get('pass_rate', 100):.1f}% | "
                f"{rr.get('failed_count', 0)} / {rr.get('total_count', 0)} |"
            )
        lines.append("")

    if failed_rules:
        lines += [
            "## Failed Rules",
            "",
        ]
        for fr in failed_rules:
            lines += [
                f"### ❌ {fr['rule_name']}",
                "",
                f"- **Severity:** {fr['severity']}",
                f"- **Message:** {fr.get('message', '')}",
                f"- **Failed Rows:** {fr.get('failed_count', 0)} / {fr.get('total_count', 0)}",
            ]
            if fr.get("sample_failures"):
                lines.append(f"- **Sample Failures:** `{fr['sample_failures']}`")
            lines.append("")

    if recs:
        lines += ["## Recommendations", ""]
        for i, rec in enumerate(recs, 1):
            lines.append(f"{i}. {rec}")
        lines.append("")

    lines += [
        "---",
        f"*Generated by DataPipeline CLI · Validation ID: {summary.get('validation_id', '')}*",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Governance Report
# ---------------------------------------------------------------------------


def _format_governance(data: dict[str, Any]) -> str:
    lines: list[str] = []
    ds = data.get("dataset_info", {})
    ownership = data.get("ownership", {})
    cls_info = data.get("classification", {})
    lc = data.get("lifecycle", {})
    compliance = data.get("compliance_status", {})
    recs = data.get("recommendations", [])
    tags = data.get("tags", [])

    lines += [
        "# Governance Report",
        "",
        "## Dataset Information",
        "",
        f"| Field | Value |",
        f"|-------|-------|",
        f"| **Name** | {ds.get('name', 'N/A')} |",
        f"| **Dataset ID** | `{ds.get('dataset_id', 'N/A')}` |",
        f"| **Version** | {ds.get('version', 'N/A')} |",
        f"| **Rows** | {ds.get('row_count', 0):,} |",
        f"| **Ingested At** | {ds.get('ingested_at', 'N/A')} |",
        "",
        "## Ownership",
        "",
        f"| Field | Value | Status |",
        f"|-------|-------|--------|",
        f"| **Owner** | {ownership.get('owner', 'Not assigned')} | {'✅' if ownership.get('has_owner') else '❌'} |",
        f"| **Steward** | {ownership.get('steward', 'Not assigned')} | {'✅' if ownership.get('has_steward') else '❌'} |",
        "",
        "## Classification & Domain",
        "",
        f"| Field | Value | Status |",
        f"|-------|-------|--------|",
        f"| **Classification** | {cls_info.get('classification', 'N/A')} | ✅ |",
        f"| **Domain** | {cls_info.get('domain', 'Not assigned')} | {'✅' if cls_info.get('has_domain') else '❌'} |",
        "",
        "## Lifecycle",
        "",
        f"| Field | Value |",
        f"|-------|-------|",
        f"| **State** | {lc.get('state', 'N/A')} |",
        f"| **Created At** | {lc.get('created_at', 'N/A')} |",
        f"| **Updated At** | {lc.get('updated_at', 'N/A')} |",
        f"| **Governance ID** | `{lc.get('governance_id', 'N/A')}` |",
        "",
        "## Compliance Status",
        "",
        f"**Overall: {'✅ Compliant' if compliance.get('is_compliant') else '❌ Non-Compliant'}**",
        "",
        "| Check | Status |",
        "|-------|--------|",
        f"| Owner assigned | {'✅' if compliance.get('has_owner') else '❌'} |",
        f"| Steward assigned | {'✅' if compliance.get('has_steward') else '❌'} |",
        f"| Domain assigned | {'✅' if compliance.get('has_domain') else '❌'} |",
        f"| Classification set | {'✅' if compliance.get('has_classification') else '❌'} |",
        "",
    ]

    if tags:
        lines += ["## Tags", "", ", ".join(f"`{t}`" for t in tags), ""]

    if recs:
        lines += ["## Recommendations", ""]
        for i, rec in enumerate(recs, 1):
            lines.append(f"{i}. {rec}")
        lines.append("")

    lines += [
        "---",
        f"*Generated by DataPipeline CLI · Governance ID: {lc.get('governance_id', '')}*",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Audit Report
# ---------------------------------------------------------------------------


def _format_audit(data: dict[str, Any]) -> str:
    lines: list[str] = []
    corr_id = data.get("correlation_id", "")
    total = data.get("total_events", 0)
    by_outcome = data.get("by_outcome", {})
    by_command = data.get("by_command", {})
    timeline = data.get("timeline", [])
    failures = data.get("failure_details", [])
    avg_dur = data.get("average_duration_ms", 0)

    lines += [
        "# Audit Report",
        "",
        f"**Correlation ID:** `{corr_id}`" if corr_id else "",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| **Total Events** | {total} |",
        f"| **Successes** | {by_outcome.get('success', 0)} |",
        f"| **Failures** | {by_outcome.get('failure', 0)} |",
        f"| **Partial** | {by_outcome.get('partial', 0)} |",
        f"| **Average Duration** | {avg_dur:.1f} ms |",
        f"| **Total Duration** | {data.get('total_duration_ms', 0):.1f} ms |",
        "",
    ]

    if by_command:
        lines += [
            "## Commands",
            "",
            "| Command | Count | Avg Duration (ms) |",
            "|---------|-------|-------------------|",
        ]
        for cmd, stats in sorted(by_command.items()):
            lines.append(
                f"| `{cmd}` | {stats['count']} | {stats.get('avg_duration_ms', 0):.1f} |"
            )
        lines.append("")

    if timeline:
        lines += [
            "## Timeline",
            "",
            "| # | Timestamp | Command | Stage | Outcome | Duration (ms) |",
            "|---|-----------|---------|-------|---------|---------------|",
        ]
        for i, entry in enumerate(timeline, 1):
            outcome_icon = "✅" if entry["outcome"] == "success" else ("❌" if entry["outcome"] == "failure" else "⚠️")
            lines.append(
                f"| {i} | {entry['timestamp']} | `{entry['command']}` | "
                f"{entry.get('stage', '')} | {outcome_icon} {entry['outcome']} | "
                f"{entry['duration_ms']:.1f} |"
            )
        lines.append("")

    if failures:
        lines += [
            "## Failure Details",
            "",
        ]
        for fail in failures:
            lines += [
                f"### ❌ `{fail['command']}` — {fail['timestamp']}",
                "",
                f"- **Stage:** {fail.get('stage', 'N/A')}",
                f"- **Error Type:** {fail.get('error_type', 'N/A')}",
                f"- **Error Message:** {fail.get('error_message', 'N/A')}",
                f"- **Event ID:** `{fail['event_id']}`",
                "",
            ]

    lines += [
        "---",
        "*Generated by DataPipeline CLI Audit Engine*",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Lineage Report
# ---------------------------------------------------------------------------


def _format_lineage(data: dict[str, Any]) -> str:
    lines: list[str] = []
    src = data.get("source_dataset", {})
    stages = data.get("stages", [])
    edges = data.get("edges_list", [])
    mermaid = data.get("mermaid_diagram", "")
    graph_summary = data.get("graph_summary", {})

    lines += [
        "# Lineage Report",
        "",
        "## Source Dataset",
        "",
        f"| Field | Value |",
        f"|-------|-------|",
        f"| **Name** | {src.get('name', 'N/A')} |",
        f"| **Dataset ID** | `{src.get('dataset_id', 'N/A')}` |",
        f"| **Source Path** | `{src.get('source_path', 'N/A')}` |",
        f"| **Rows** | {src.get('row_count', 0):,} |",
        f"| **Ingested At** | {src.get('ingested_at', 'N/A')} |",
        f"| **Correlation ID** | `{src.get('correlation_id', 'N/A')}` |",
        "",
        "## Graph Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| **Nodes** | {graph_summary.get('node_count', 0)} |",
        f"| **Edges** | {graph_summary.get('edge_count', 0)} |",
        f"| **Depth** | {graph_summary.get('depth', 0)} |",
        f"| **Stages** | {len(stages)} |",
        "",
    ]

    if stages:
        lines += [
            "## Pipeline Stages",
            "",
            " → ".join(f"`{s}`" for s in stages),
            "",
        ]

    if mermaid:
        lines += [
            "## Lineage Diagram",
            "",
            "```mermaid",
            mermaid,
            "```",
            "",
        ]

    if edges:
        lines += [
            "## Edge Table",
            "",
            "| # | Source (ID) | Target (ID) | Operation | Stage | Executed At |",
            "|---|-------------|-------------|-----------|-------|-------------|",
        ]
        for i, edge in enumerate(edges, 1):
            lines.append(
                f"| {i} | `{edge['source'][:12]}...` | `{edge['target'][:12]}...` | "
                f"{edge['operation']} | {edge.get('stage', '')} | {edge['executed_at']} |"
            )
        lines.append("")

    lines += [
        "---",
        f"*Generated by DataPipeline CLI · Dataset: {src.get('name', '')}*",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Generic fallback
# ---------------------------------------------------------------------------


def _format_generic(data: dict[str, Any]) -> str:
    """Generic Markdown for unknown report types."""
    import json
    lines = [
        "# Report",
        "",
        "```json",
        json.dumps(data, indent=2, default=str),
        "```",
    ]
    return "\n".join(lines)


def _progress_bar(score: float, width: int = 10) -> str:
    """Render a simple ASCII progress bar for a 0-1 score."""
    filled = int(round(score * width))
    empty = width - filled
    return "█" * filled + "░" * empty

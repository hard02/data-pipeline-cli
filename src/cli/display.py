"""
DataPipeline CLI — Rich Display Components

Centralised Rich-powered rendering for tables, panels, progress indicators,
quality score bars, and formatted output across all CLI commands.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text
from rich import print as rprint

from src.common.constants import (
    CLI_APP_NAME,
    CLI_APP_TAGLINE,
    CLI_APP_VERSION,
    COLOR_DIM,
    COLOR_FAILURE,
    COLOR_INFO,
    COLOR_SUCCESS,
    COLOR_WARNING,
)
from src.common.utils import format_bytes, format_duration

console = Console()
error_console = Console(stderr=True)


# ---------------------------------------------------------------------------
# Banner
# ---------------------------------------------------------------------------


def print_banner() -> None:
    """Print the DataPipeline CLI banner."""
    banner = Text()
    banner.append(f"  {CLI_APP_NAME}", style="bold cyan")
    banner.append(f"  v{CLI_APP_VERSION}", style="dim")
    banner.append(f"\n  {CLI_APP_TAGLINE}", style="dim")
    console.print(Panel(banner, border_style="cyan", padding=(0, 2)))


# ---------------------------------------------------------------------------
# Stage spinners
# ---------------------------------------------------------------------------


def make_progress() -> Progress:
    """Create a Rich progress bar for pipeline stages."""
    return Progress(
        SpinnerColumn(),
        TextColumn("[bold]{task.description}"),
        BarColumn(bar_width=30),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
    )


# ---------------------------------------------------------------------------
# Status indicators
# ---------------------------------------------------------------------------


def status_badge(passed: bool, *, true_text: str = "PASS", false_text: str = "FAIL") -> Text:
    t = Text()
    if passed:
        t.append(f" {true_text} ", style=f"bold white on green")
    else:
        t.append(f" {false_text} ", style=f"bold white on red")
    return t


def severity_badge(severity: str) -> Text:
    colors = {
        "info": "bold white on blue",
        "warning": "bold black on yellow",
        "error": "bold white on red",
        "critical": "bold white on dark_red",
    }
    style = colors.get(severity.lower(), "white")
    t = Text()
    t.append(f" {severity.upper()} ", style=style)
    return t


def outcome_badge(outcome: str) -> Text:
    colors = {
        "success": "bold white on green",
        "failure": "bold white on red",
        "partial": "bold black on yellow",
    }
    style = colors.get(outcome.lower(), "white")
    t = Text()
    t.append(f" {outcome.upper()} ", style=style)
    return t


# ---------------------------------------------------------------------------
# Quality score display
# ---------------------------------------------------------------------------


def print_quality_score(score: Any) -> None:
    """Print a quality score breakdown as a table with score bars."""
    table = Table(
        title="📊 Quality Score",
        box=box.ROUNDED,
        border_style="cyan",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Dimension", style="bold", width=18)
    table.add_column("Score", width=12)
    table.add_column("Bar", width=30)

    dims = [
        ("Completeness", score.completeness),
        ("Validity", score.validity),
        ("Consistency", score.consistency),
        ("Uniqueness", score.uniqueness),
    ]
    for dim, val in dims:
        pct = val * 100
        filled = int(pct / 5)
        bar = "█" * filled + "░" * (20 - filled)
        color = COLOR_SUCCESS if pct >= 90 else COLOR_WARNING if pct >= 70 else COLOR_FAILURE
        table.add_row(
            dim,
            Text(f"{pct:5.1f}%", style=color),
            Text(bar, style=color),
        )

    overall = score.overall * 100
    color = COLOR_SUCCESS if overall >= 90 else COLOR_WARNING if overall >= 70 else COLOR_FAILURE
    filled = int(overall / 5)
    bar = "█" * filled + "░" * (20 - filled)
    table.add_row(
        Text("Overall", style="bold"),
        Text(f"{overall:5.1f}%", style=f"bold {color}"),
        Text(bar, style=f"bold {color}"),
    )
    console.print(table)


# ---------------------------------------------------------------------------
# Validation rules table
# ---------------------------------------------------------------------------


def print_validation_report(report: Any) -> None:
    """Print a rich validation report summary."""
    # Header panel
    status_text = "✅ PASSED" if report.passed else "❌ FAILED"
    status_style = COLOR_SUCCESS if report.passed else COLOR_FAILURE
    console.print(
        Panel(
            f"[{status_style}]{status_text}[/] — "
            f"{report.rules_passed}/{report.total_rules} rules passed",
            title="[bold]Validation Report[/bold]",
            border_style="green" if report.passed else "red",
        )
    )

    print_quality_score(report.quality_score)

    # Rules table
    table = Table(
        title="📋 Rule Results",
        box=box.ROUNDED,
        border_style="blue",
        header_style="bold blue",
    )
    table.add_column("Rule", style="bold")
    table.add_column("Type", width=14)
    table.add_column("Status", width=10)
    table.add_column("Severity", width=12)
    table.add_column("Failed", justify="right", width=10)
    table.add_column("Pass Rate", justify="right", width=12)
    table.add_column("Message")

    for rr in report.rule_results:
        pct = f"{rr.pass_rate*100:.1f}%"
        color = COLOR_SUCCESS if rr.passed else COLOR_FAILURE
        table.add_row(
            rr.rule_name,
            Text(rr.rule_type, style=COLOR_DIM),
            status_badge(rr.passed),
            severity_badge(rr.severity),
            Text(str(rr.failed_count), style=color),
            Text(pct, style=color),
            Text(rr.message[:60] if rr.message else "", style=COLOR_DIM),
        )
    console.print(table)


# ---------------------------------------------------------------------------
# Dataset info panel
# ---------------------------------------------------------------------------


def print_dataset_info(dataset: Any) -> None:
    """Print a dataset summary panel."""
    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    table.add_column("Key", style="bold cyan")
    table.add_column("Value")

    rows = [
        ("Dataset ID", dataset.dataset_id),
        ("Name", dataset.name),
        ("Source", dataset.source_path),
        ("Rows", f"{dataset.row_count:,}"),
        ("Columns", str(dataset.column_count)),
        ("Size", format_bytes(dataset.file_size_bytes)),
        ("Hash", dataset.file_hash[:16] + "..."),
        ("Ingested", dataset.ingested_at.strftime("%Y-%m-%d %H:%M:%S UTC")),
        ("Ingested By", dataset.ingested_by),
    ]
    for k, v in rows:
        table.add_row(k, str(v))

    console.print(Panel(table, title="[bold]📦 Dataset Info[/bold]", border_style="cyan"))


# ---------------------------------------------------------------------------
# Audit events table
# ---------------------------------------------------------------------------


def print_audit_table(events: list[Any]) -> None:
    """Print audit events as a table."""
    table = Table(
        title=f"🔍 Audit Log ({len(events)} events)",
        box=box.ROUNDED,
        border_style="magenta",
        header_style="bold magenta",
    )
    table.add_column("Timestamp", width=22)
    table.add_column("Actor", width=14)
    table.add_column("Command", width=18)
    table.add_column("Stage", width=14)
    table.add_column("Outcome", width=12)
    table.add_column("Duration", justify="right", width=12)

    for ev in events:
        ts = ev.timestamp.strftime("%Y-%m-%d %H:%M:%S") if isinstance(ev.timestamp, datetime) else str(ev.timestamp)
        table.add_row(
            Text(ts, style=COLOR_DIM),
            ev.actor,
            Text(ev.command, style="bold"),
            Text(ev.stage, style=COLOR_DIM),
            outcome_badge(ev.outcome),
            Text(format_duration(ev.duration_ms), style=COLOR_DIM),
        )
    console.print(table)


# ---------------------------------------------------------------------------
# Lineage display
# ---------------------------------------------------------------------------


def print_lineage_graph(graph: Any, dataset_id: str) -> None:
    """Print a lineage graph as a table and Mermaid snippet."""
    edges = graph.get_edges()
    nodes = graph.get_nodes()

    console.print(Panel(
        f"[bold cyan]Nodes:[/] {len(nodes)}  [bold cyan]Edges:[/] {len(edges)}  [bold cyan]Depth:[/] {graph.get_depth()}",
        title="[bold]🔗 Lineage Graph[/bold]",
        border_style="cyan",
    ))

    table = Table(box=box.ROUNDED, header_style="bold blue", border_style="blue")
    table.add_column("Source", style="bold")
    table.add_column("→", width=3, justify="center")
    table.add_column("Target", style="bold")
    table.add_column("Operation", style=COLOR_DIM)

    for source, target, operation in edges:
        table.add_row(source[:36], "→", target[:36], operation)
    console.print(table)

    mermaid = graph.to_mermaid()
    if mermaid:
        console.print("\n[bold]Mermaid Diagram:[/bold]")
        console.print(Syntax(mermaid, "text", theme="monokai", padding=1))


# ---------------------------------------------------------------------------
# Pipeline run summary
# ---------------------------------------------------------------------------


def print_pipeline_result(result: Any, summary: Any) -> None:
    """Print the full pipeline run result panel."""
    status_icon = "✅" if result.status.value == "success" else "⚠️" if result.status.value == "partial" else "❌"
    status_color = "green" if result.status.value == "success" else "yellow" if result.status.value == "partial" else "red"

    console.print()
    console.print(Panel(
        f"[bold {status_color}]{status_icon} {result.status.value.upper()}[/bold {status_color}]\n"
        f"[dim]{result.summary}[/dim]",
        title=f"[bold]Pipeline Run — {result.dataset_name}[/bold]",
        border_style=status_color,
    ))

    # Stages table
    table = Table(box=box.ROUNDED, header_style="bold", border_style="blue")
    table.add_column("Stage", style="bold")
    table.add_column("Status", width=10)
    table.add_column("Duration", justify="right", width=12)
    table.add_column("Details")

    for stage in result.stages:
        art = stage.artifacts
        details = ", ".join(f"{k}={v}" for k, v in list(art.items())[:3]) if art else stage.error_message[:60]
        table.add_row(
            stage.stage.value,
            status_badge(stage.status.value == "success"),
            Text(format_duration(stage.duration_ms), style=COLOR_DIM),
            Text(details, style=COLOR_DIM),
        )
    console.print(table)

    if result.quality_score:
        print_quality_score(result.quality_score)

    # Reports
    if result.report_paths:
        console.print("\n[bold]📄 Generated Reports:[/bold]")
        for key, path in result.report_paths.items():
            console.print(f"  [cyan]{key}[/cyan]: [dim]{path}[/dim]")

    console.print(f"\n[dim]Run ID: {result.run_id} | "
                  f"Duration: {format_duration(result.duration_ms)} | "
                  f"Correlation: {result.correlation_id}[/dim]")


# ---------------------------------------------------------------------------
# Governance display
# ---------------------------------------------------------------------------


def print_governance_record(record: Any, compliance: dict[str, Any] | None = None) -> None:
    """Print governance metadata as a panel."""
    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    table.add_column("Key", style="bold cyan")
    table.add_column("Value")

    rows = [
        ("Dataset ID", record.dataset_id),
        ("Owner", record.owner or "[dim]Not set[/dim]"),
        ("Steward", record.steward or "[dim]Not set[/dim]"),
        ("Domain", record.domain or "[dim]Not set[/dim]"),
        ("Classification", record.classification.value),
        ("Lifecycle", record.lifecycle_state.value),
        ("Tags", ", ".join(record.tags) if record.tags else "[dim]None[/dim]"),
        ("Updated", record.updated_at.strftime("%Y-%m-%d %H:%M:%S UTC")),
    ]
    for k, v in rows:
        table.add_row(k, v)

    console.print(Panel(table, title="[bold]🏛  Governance Record[/bold]", border_style="magenta"))

    if compliance:
        is_compliant = compliance.get("is_compliant", False)
        console.print(
            f"  Compliance: {'[green]✓ Compliant[/green]' if is_compliant else '[red]✗ Non-compliant[/red]'}"
        )
        for k, v in compliance.items():
            if k != "is_compliant":
                icon = "✓" if v else "✗"
                style = "green" if v else "red"
                console.print(f"  [{style}]{icon}[/{style}] {k.replace('_', ' ').title()}")


# ---------------------------------------------------------------------------
# Anomaly report display
# ---------------------------------------------------------------------------


def print_anomaly_report(report: Any) -> None:
    """Print anomaly findings as a table."""
    total = report.total_findings
    if total == 0:
        console.print(Panel("[green]✓ No anomalies detected[/green]", title="Anomaly Detection", border_style="green"))
        return

    console.print(Panel(
        f"[bold red]{total} anomaly findings[/bold red] — "
        f"Critical: {report.critical_count} | Error: {report.error_count} | Warning: {report.warning_count}",
        title="[bold]⚠️  Anomaly Detection Report[/bold]",
        border_style="red" if report.critical_count else "yellow",
    ))

    table = Table(box=box.ROUNDED, header_style="bold red", border_style="red")
    table.add_column("Detector", style="bold")
    table.add_column("Column", width=20)
    table.add_column("Category", width=16)
    table.add_column("Severity", width=12)
    table.add_column("Description")
    table.add_column("Action", style=COLOR_DIM)

    for finding in report.findings:
        table.add_row(
            finding.detector_name,
            finding.column or "-",
            finding.category.value,
            severity_badge(finding.severity.value),
            finding.description[:60],
            finding.recommended_action[:50] if finding.recommended_action else "",
        )
    console.print(table)


# ---------------------------------------------------------------------------
# JSON display helper
# ---------------------------------------------------------------------------


def print_json(data: dict[str, Any]) -> None:
    """Pretty-print a dict as syntax-highlighted JSON."""
    import json
    console.print(Syntax(json.dumps(data, indent=2, default=str), "json", theme="monokai"))


# ---------------------------------------------------------------------------
# Error display
# ---------------------------------------------------------------------------


def print_error(message: str, *, remediation: str = "", details: str = "") -> None:
    """Print a formatted error panel to stderr."""
    content = f"[bold red]Error:[/bold red] {message}"
    if details:
        content += f"\n[dim]Details: {details}[/dim]"
    if remediation:
        content += f"\n[yellow]💡 Remediation:[/yellow] {remediation}"
    error_console.print(Panel(content, border_style="red"))


def print_warning(message: str) -> None:
    """Print a formatted warning message."""
    console.print(f"[yellow]⚠️  {message}[/yellow]")


def print_success(message: str) -> None:
    """Print a formatted success message."""
    console.print(f"[green]✅ {message}[/green]")


def print_info(message: str) -> None:
    """Print an informational message."""
    console.print(f"[cyan]ℹ  {message}[/cyan]")

"""
DataPipeline CLI — HTML Report Formatter

Renders report dictionaries as self-contained, dark-themed HTML documents
using Jinja2 templates. Falls back to programmatically-built HTML when
template files are not available, ensuring zero external file dependency
at runtime.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


class HtmlFormatter:
    """Formats report data as a self-contained HTML document.

    Attempts to load a Jinja2 template from *template_dir*. If templates
    are unavailable (no Jinja2 installed, or template files missing), it
    falls back to generating clean, dark-themed HTML programmatically so
    the formatter always produces valid output.

    Args:
        template_dir: Optional directory containing ``*.html.j2`` templates.
                      Defaults to the ``templates/`` directory adjacent to
                      this file's package (``src/reporting/templates/``).
    """

    def __init__(self, template_dir: Path | None = None) -> None:
        if template_dir is None:
            template_dir = Path(__file__).resolve().parent.parent / "templates"
        self._template_dir = template_dir
        self._jinja_env: Any = None
        self._try_load_jinja()

    def _try_load_jinja(self) -> None:
        """Attempt to initialise a Jinja2 Environment over template_dir."""
        try:
            from jinja2 import Environment, FileSystemLoader, select_autoescape
            if self._template_dir.exists():
                self._jinja_env = Environment(
                    loader=FileSystemLoader(str(self._template_dir)),
                    autoescape=select_autoescape(["html", "j2"]),
                )
        except ImportError:
            self._jinja_env = None

    def format(self, data: dict[str, Any], report_type: str) -> str:
        """Format report data as a self-contained HTML string.

        Args:
            data: The report dictionary produced by a generator.
            report_type: One of "quality", "governance", "audit", "lineage".

        Returns:
            A complete HTML document as a string.
        """
        template_name = f"{report_type}_report.html.j2"
        if self._jinja_env is not None:
            try:
                tmpl = self._jinja_env.get_template(template_name)
                return tmpl.render(data=data, report_type=report_type)
            except Exception:
                pass  # Fall through to programmatic generation

        # Programmatic fallback
        return _build_html(data, report_type)


# ---------------------------------------------------------------------------
# Programmatic HTML generation
# ---------------------------------------------------------------------------

_CSS = """
:root {
  --bg: #0d1117;
  --surface: #161b22;
  --surface2: #21262d;
  --border: #30363d;
  --text: #e6edf3;
  --text-muted: #8b949e;
  --accent: #58a6ff;
  --success: #3fb950;
  --warning: #d29922;
  --danger: #f85149;
  --info: #79c0ff;
  --badge-public: #3fb950;
  --badge-internal: #58a6ff;
  --badge-confidential: #d29922;
  --badge-restricted: #f85149;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif;
  font-size: 14px;
  line-height: 1.6;
  padding: 32px;
}
h1 { font-size: 28px; font-weight: 700; color: var(--accent); margin-bottom: 8px; }
h2 { font-size: 18px; font-weight: 600; color: var(--text); margin: 28px 0 12px; border-bottom: 1px solid var(--border); padding-bottom: 6px; }
h3 { font-size: 15px; font-weight: 600; color: var(--info); margin: 16px 0 8px; }
.subtitle { color: var(--text-muted); font-size: 13px; margin-bottom: 24px; }
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 20px;
}
.card-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 16px; margin-bottom: 20px; }
.metric-card {
  background: var(--surface2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 16px;
  text-align: center;
}
.metric-value { font-size: 32px; font-weight: 700; color: var(--accent); }
.metric-label { font-size: 12px; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.05em; margin-top: 4px; }
.metric-grade { font-size: 13px; color: var(--success); margin-top: 2px; }
.progress-bar {
  background: var(--surface2);
  border-radius: 4px;
  height: 8px;
  margin-top: 8px;
  overflow: hidden;
}
.progress-fill { height: 100%; border-radius: 4px; transition: width 0.3s; }
.fill-excellent { background: var(--success); }
.fill-good { background: #56d364; }
.fill-fair { background: var(--warning); }
.fill-poor { background: #e3b341; }
.fill-critical { background: var(--danger); }
table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 12px; }
thead tr { background: var(--surface2); }
th { padding: 10px 14px; text-align: left; font-weight: 600; color: var(--text-muted); border-bottom: 1px solid var(--border); }
td { padding: 9px 14px; border-bottom: 1px solid var(--border); vertical-align: top; }
tr:hover { background: var(--surface2); }
.badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
}
.badge-success { background: rgba(63,185,80,0.15); color: var(--success); }
.badge-danger  { background: rgba(248,81,73,0.15);  color: var(--danger); }
.badge-warning { background: rgba(210,153,34,0.15); color: var(--warning); }
.badge-info    { background: rgba(88,166,255,0.15); color: var(--accent); }
.badge-public        { background: rgba(63,185,80,0.15);  color: var(--badge-public); }
.badge-internal      { background: rgba(88,166,255,0.15); color: var(--badge-internal); }
.badge-confidential  { background: rgba(210,153,34,0.15); color: var(--badge-confidential); }
.badge-restricted    { background: rgba(248,81,73,0.15);  color: var(--badge-restricted); }
.icon-pass { color: var(--success); }
.icon-fail { color: var(--danger); }
.mermaid-block { background: var(--surface2); border: 1px solid var(--border); border-radius: 6px; padding: 16px; font-family: monospace; white-space: pre; overflow-x: auto; font-size: 12px; color: var(--info); }
.kv-table td:first-child { color: var(--text-muted); font-weight: 500; width: 200px; }
code { background: var(--surface2); padding: 1px 5px; border-radius: 3px; font-family: monospace; font-size: 12px; color: var(--info); }
.rec-list { list-style: none; padding: 0; }
.rec-list li { padding: 8px 12px; margin-bottom: 6px; background: var(--surface2); border-left: 3px solid var(--accent); border-radius: 4px; }
footer { margin-top: 40px; padding-top: 16px; border-top: 1px solid var(--border); color: var(--text-muted); font-size: 12px; }
"""


def _html_head(title: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
{_CSS}
</style>
</head>
<body>
"""


def _html_foot() -> str:
    now = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"""
<footer>Generated by <strong>DataPipeline CLI</strong> &mdash; {now}</footer>
</body>
</html>"""


def _kv_table(pairs: list[tuple[str, str]]) -> str:
    rows = "".join(
        f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in pairs
    )
    return f'<table class="kv-table"><tbody>{rows}</tbody></table>'


def _badge(text: str, variant: str = "info") -> str:
    return f'<span class="badge badge-{variant}">{text}</span>'


def _pass_icon(passed: bool) -> str:
    return '<span class="icon-pass">✔</span>' if passed else '<span class="icon-fail">✘</span>'


def _progress(score: float) -> str:
    pct = min(100, max(0, score * 100))
    if score >= 0.95:
        cls = "fill-excellent"
    elif score >= 0.85:
        cls = "fill-good"
    elif score >= 0.70:
        cls = "fill-fair"
    elif score >= 0.50:
        cls = "fill-poor"
    else:
        cls = "fill-critical"
    return (
        f'<div class="progress-bar">'
        f'<div class="progress-fill {cls}" style="width:{pct:.1f}%"></div>'
        f"</div>"
    )


def _build_html(data: dict[str, Any], report_type: str) -> str:
    """Dispatch to per-type HTML builder."""
    builders = {
        "quality": _html_quality,
        "governance": _html_governance,
        "audit": _html_audit,
        "lineage": _html_lineage,
    }
    fn = builders.get(report_type, _html_generic)
    return fn(data)


def _html_quality(data: dict[str, Any]) -> str:
    ds = data.get("dataset_info", {})
    qs = data.get("quality_score", {})
    summary = data.get("summary", {})
    rule_results = data.get("rule_results", [])
    failed_rules = data.get("failed_rules", [])
    recs = data.get("recommendations", [])
    overall = qs.get("overall", {})

    status_badge = _badge("PASSED", "success") if summary.get("passed") else _badge("FAILED", "danger")

    # Metric cards
    dims = ["completeness", "validity", "consistency", "uniqueness"]
    metric_cards = ""
    for dim in dims:
        d = qs.get(dim, {})
        score = d.get("score", 0)
        pct = d.get("percentage", 0)
        label = d.get("label", "")
        metric_cards += (
            f'<div class="metric-card">'
            f'<div class="metric-value">{pct:.1f}%</div>'
            f'<div class="metric-label">{dim}</div>'
            f'<div class="metric-grade">{label}</div>'
            f"{_progress(score)}"
            f"</div>"
        )

    # Rule results table
    rule_rows = ""
    for rr in rule_results:
        status_icon = _pass_icon(rr.get("passed", True))
        sev = rr.get("severity", "")
        sev_cls = "danger" if sev == "critical" else ("warning" if sev == "error" else "info")
        rule_rows += (
            f"<tr>"
            f"<td>{rr['rule_name']}</td>"
            f"<td><code>{rr['rule_type']}</code></td>"
            f"<td>{status_icon}</td>"
            f"<td>{_badge(sev, sev_cls)}</td>"
            f"<td>{rr.get('pass_rate', 100):.1f}%</td>"
            f"<td>{rr.get('failed_count', 0)} / {rr.get('total_count', 0)}</td>"
            f"</tr>"
        )

    # Failed rules section
    failed_html = ""
    for fr in failed_rules:
        samples = ", ".join(str(s) for s in fr.get("sample_failures", [])[:3])
        failed_html += (
            f'<div class="card">'
            f'<h3>❌ {fr["rule_name"]}</h3>'
            f'<p><strong>Severity:</strong> {_badge(fr["severity"], "danger")}</p>'
            f'<p><strong>Message:</strong> {fr.get("message", "")}</p>'
            f'<p><strong>Failed:</strong> {fr.get("failed_count", 0)} / {fr.get("total_count", 0)} rows</p>'
            + (f'<p><strong>Samples:</strong> <code>{samples}</code></p>' if samples else "")
            + "</div>"
        )

    recs_html = ""
    if recs:
        items = "".join(f"<li>{r}</li>" for r in recs)
        recs_html = f'<ul class="rec-list">{items}</ul>'

    html = _html_head("Quality Report — DataPipeline CLI")
    html += f"""
<h1>📊 Data Quality Report</h1>
<p class="subtitle">Dataset: <strong>{ds.get("name", "N/A")}</strong> &nbsp;|&nbsp; Status: {status_badge}
&nbsp;|&nbsp; Overall Score: <strong>{overall.get("percentage", 0):.1f}%</strong> ({overall.get("label", "")})</p>

<h2>Dataset Information</h2>
{_kv_table([
    ("Dataset ID", f'<code>{ds.get("dataset_id","")}</code>'),
    ("Source Path", f'<code>{ds.get("source_path","")}</code>'),
    ("Version", str(ds.get("version",""))),
    ("Rows", f'{ds.get("row_count",0):,}'),
    ("Columns", str(ds.get("column_count",""))),
    ("File Size", f'{ds.get("file_size_bytes",0):,} bytes'),
    ("Ingested At", str(ds.get("ingested_at",""))),
])}

<h2>Quality Scores</h2>
<div class="card-grid">{metric_cards}</div>

<h2>Validation Summary</h2>
{_kv_table([
    ("Status", status_badge),
    ("Total Rules", str(summary.get("total_rules", 0))),
    ("Rules Passed", str(summary.get("rules_passed", 0))),
    ("Rules Failed", str(summary.get("rules_failed", 0))),
    ("Pass Rate", f'{summary.get("pass_rate", 0):.1f}%'),
    ("Duration", f'{summary.get("duration_ms", 0):.1f} ms'),
])}

<h2>Rule Results</h2>
<table>
  <thead><tr><th>Rule</th><th>Type</th><th>Status</th><th>Severity</th><th>Pass Rate</th><th>Failed / Total</th></tr></thead>
  <tbody>{rule_rows}</tbody>
</table>
"""
    if failed_rules:
        html += "<h2>Failed Rules</h2>" + failed_html
    if recs:
        html += f"<h2>Recommendations</h2>{recs_html}"

    html += _html_foot()
    return html


def _html_governance(data: dict[str, Any]) -> str:
    ds = data.get("dataset_info", {})
    ownership = data.get("ownership", {})
    cls_info = data.get("classification", {})
    lc = data.get("lifecycle", {})
    compliance = data.get("compliance_status", {})
    tags = data.get("tags", [])
    recs = data.get("recommendations", [])

    is_compliant = compliance.get("is_compliant", False)
    status_badge = _badge("COMPLIANT", "success") if is_compliant else _badge("NON-COMPLIANT", "danger")
    cls_val = cls_info.get("classification", "internal")
    cls_badge = _badge(cls_val, cls_val)

    checks = [
        ("Owner assigned", compliance.get("has_owner", False)),
        ("Steward assigned", compliance.get("has_steward", False)),
        ("Domain assigned", compliance.get("has_domain", False)),
        ("Classification set", compliance.get("has_classification", False)),
    ]
    check_rows = "".join(
        f"<tr><td>{name}</td><td>{_pass_icon(val)}</td></tr>"
        for name, val in checks
    )

    tags_html = " ".join(_badge(t, "info") for t in tags) if tags else "<em>None</em>"

    recs_html = ""
    if recs:
        items = "".join(f"<li>{r}</li>" for r in recs)
        recs_html = f'<ul class="rec-list">{items}</ul>'

    html = _html_head("Governance Report — DataPipeline CLI")
    html += f"""
<h1>🏛️ Governance Report</h1>
<p class="subtitle">Dataset: <strong>{ds.get("name","N/A")}</strong> &nbsp;|&nbsp;
Compliance: {status_badge} &nbsp;|&nbsp; Classification: {cls_badge}</p>

<h2>Dataset Information</h2>
{_kv_table([
    ("Dataset ID", f'<code>{ds.get("dataset_id","")}</code>'),
    ("Version", str(ds.get("version",""))),
    ("Rows", f'{ds.get("row_count",0):,}'),
    ("Ingested At", str(ds.get("ingested_at",""))),
])}

<h2>Ownership</h2>
{_kv_table([
    ("Owner", ownership.get("owner","Not assigned") + " " + _pass_icon(ownership.get("has_owner",False))),
    ("Steward", ownership.get("steward","Not assigned") + " " + _pass_icon(ownership.get("has_steward",False))),
])}

<h2>Classification &amp; Domain</h2>
{_kv_table([
    ("Classification", cls_badge),
    ("Domain", cls_info.get("domain","Not assigned") + " " + _pass_icon(cls_info.get("has_domain",False))),
])}

<h2>Lifecycle</h2>
{_kv_table([
    ("State", lc.get("state","N/A")),
    ("Created At", lc.get("created_at","N/A")),
    ("Updated At", lc.get("updated_at","N/A")),
    ("Governance ID", f'<code>{lc.get("governance_id","")}</code>'),
])}

<h2>Compliance Status</h2>
<table>
  <thead><tr><th>Check</th><th>Status</th></tr></thead>
  <tbody>{check_rows}</tbody>
</table>

<h2>Tags</h2>
<p>{tags_html}</p>
"""
    if recs:
        html += f"<h2>Recommendations</h2>{recs_html}"

    html += _html_foot()
    return html


def _html_audit(data: dict[str, Any]) -> str:
    corr_id = data.get("correlation_id", "")
    total = data.get("total_events", 0)
    by_outcome = data.get("by_outcome", {})
    by_command = data.get("by_command", {})
    timeline = data.get("timeline", [])
    failures = data.get("failure_details", [])
    avg_dur = data.get("average_duration_ms", 0)

    # Metric cards
    metric_cards = (
        f'<div class="metric-card"><div class="metric-value">{total}</div>'
        f'<div class="metric-label">Total Events</div></div>'
        f'<div class="metric-card"><div class="metric-value" style="color:var(--success)">'
        f'{by_outcome.get("success",0)}</div><div class="metric-label">Successes</div></div>'
        f'<div class="metric-card"><div class="metric-value" style="color:var(--danger)">'
        f'{by_outcome.get("failure",0)}</div><div class="metric-label">Failures</div></div>'
        f'<div class="metric-card"><div class="metric-value">{avg_dur:.1f}</div>'
        f'<div class="metric-label">Avg Duration (ms)</div></div>'
    )

    # Command table
    cmd_rows = "".join(
        f"<tr><td><code>{cmd}</code></td><td>{s['count']}</td><td>{s.get('avg_duration_ms',0):.1f}</td></tr>"
        for cmd, s in sorted(by_command.items())
    )

    # Timeline table
    tl_rows = ""
    for i, entry in enumerate(timeline, 1):
        oc = entry.get("outcome", "")
        oc_badge = _badge(oc, "success" if oc == "success" else ("danger" if oc == "failure" else "warning"))
        tl_rows += (
            f"<tr><td>{i}</td>"
            f"<td>{entry['timestamp']}</td>"
            f"<td><code>{entry['command']}</code></td>"
            f"<td>{entry.get('stage','')}</td>"
            f"<td>{oc_badge}</td>"
            f"<td>{entry['duration_ms']:.1f}</td></tr>"
        )

    # Failures
    fail_html = ""
    for f in failures:
        fail_html += (
            f'<div class="card">'
            f'<h3>❌ <code>{f["command"]}</code> — {f["timestamp"]}</h3>'
            f'<p><strong>Error:</strong> {f.get("error_type","")}: {f.get("error_message","")}</p>'
            f'<p><strong>Stage:</strong> {f.get("stage","N/A")}</p>'
            f'</div>'
        )

    html = _html_head("Audit Report — DataPipeline CLI")
    html += f"""
<h1>🔍 Audit Report</h1>
<p class="subtitle">{"Correlation ID: <code>" + corr_id + "</code>" if corr_id else "All Events"}</p>

<div class="card-grid">{metric_cards}</div>

<h2>Commands</h2>
<table>
  <thead><tr><th>Command</th><th>Count</th><th>Avg Duration (ms)</th></tr></thead>
  <tbody>{cmd_rows}</tbody>
</table>

<h2>Timeline</h2>
<table>
  <thead><tr><th>#</th><th>Timestamp</th><th>Command</th><th>Stage</th><th>Outcome</th><th>Duration (ms)</th></tr></thead>
  <tbody>{tl_rows}</tbody>
</table>
"""
    if failures:
        html += f"<h2>Failures ({len(failures)})</h2>{fail_html}"

    html += _html_foot()
    return html


def _html_lineage(data: dict[str, Any]) -> str:
    src = data.get("source_dataset", {})
    stages = data.get("stages", [])
    edges = data.get("edges_list", [])
    mermaid = data.get("mermaid_diagram", "")
    graph_summary = data.get("graph_summary", {})

    stages_html = " → ".join(
        f'<span class="badge badge-info">{s}</span>' for s in stages
    )

    edge_rows = ""
    for i, edge in enumerate(edges, 1):
        src_short = edge.get("source", "")[:12] + "..."
        tgt_short = edge.get("target", "")[:12] + "..."
        edge_rows += (
            f"<tr><td>{i}</td>"
            f"<td><code>{src_short}</code></td>"
            f"<td><code>{tgt_short}</code></td>"
            f"<td>{edge.get('operation','')}</td>"
            f"<td>{edge.get('stage','')}</td>"
            f"<td>{edge.get('executed_at','')}</td></tr>"
        )

    mermaid_block = (
        f'<div class="mermaid-block">{mermaid}</div>' if mermaid else ""
    )

    html = _html_head("Lineage Report — DataPipeline CLI")
    html += f"""
<h1>🔗 Lineage Report</h1>
<p class="subtitle">Dataset: <strong>{src.get("name","N/A")}</strong></p>

<h2>Source Dataset</h2>
{_kv_table([
    ("Dataset ID", f'<code>{src.get("dataset_id","")}</code>'),
    ("Source Path", f'<code>{src.get("source_path","")}</code>'),
    ("Rows", f'{src.get("row_count",0):,}'),
    ("Ingested At", str(src.get("ingested_at",""))),
    ("Correlation ID", f'<code>{src.get("correlation_id","")}</code>'),
])}

<h2>Graph Summary</h2>
{_kv_table([
    ("Nodes", str(graph_summary.get("node_count", 0))),
    ("Edges", str(graph_summary.get("edge_count", 0))),
    ("Depth", str(graph_summary.get("depth", 0))),
])}

<h2>Pipeline Stages</h2>
<p>{stages_html}</p>

<h2>Lineage Diagram (Mermaid)</h2>
{mermaid_block}

<h2>Edge Table</h2>
<table>
  <thead><tr><th>#</th><th>Source</th><th>Target</th><th>Operation</th><th>Stage</th><th>Executed At</th></tr></thead>
  <tbody>{edge_rows}</tbody>
</table>
"""
    html += _html_foot()
    return html


def _html_generic(data: dict[str, Any]) -> str:
    pretty = json.dumps(data, indent=2, default=str)
    html = _html_head("Report — DataPipeline CLI")
    html += f'<h1>Report</h1><pre style="color:var(--info)">{pretty}</pre>'
    html += _html_foot()
    return html

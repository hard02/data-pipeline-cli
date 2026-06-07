"""
DataPipeline CLI — Main Entry Point

The root Click group with global options and all subcommands registered.
"""

from __future__ import annotations

import sys

import click
from rich.console import Console

from src.common.constants import CLI_APP_NAME, CLI_APP_VERSION
from src.cli.display import console, print_banner, print_error
from src.common.exceptions import DataPipelineError

console_err = Console(stderr=True)


# ---------------------------------------------------------------------------
# Root CLI group
# ---------------------------------------------------------------------------

@click.group(
    name="datapipeline",
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"], "max_content_width": 100},
)
@click.version_option(version=CLI_APP_VERSION, prog_name=CLI_APP_NAME)
@click.option("--config", "-c", default=None, help="Path to pipeline configuration YAML.")
@click.option("--output-dir", "-o", default=None, help="Override output directory for reports.")
@click.option("--verbose", "-v", is_flag=True, default=False, help="Enable verbose logging to console.")
@click.option("--no-banner", is_flag=True, default=False, help="Suppress the startup banner.")
@click.pass_context
def cli(
    ctx: click.Context,
    config: str | None,
    output_dir: str | None,
    verbose: bool,
    no_banner: bool,
) -> None:
    """DataPipeline CLI — Enterprise Data Engineering, Governance & Lineage Platform.

    \b
    Quick Start:
        datapipeline ingest data.csv
        datapipeline validate data.csv
        datapipeline pipeline-run data.csv

    \b
    Documentation:
        docs/CLI_REFERENCE.md    — Full command reference
        docs/CONFIGURATION.md   — Configuration guide
        docs/GOVERNANCE_GUIDE.md — Governance model
    """
    ctx.ensure_object(dict)
    ctx.obj["config_path"] = config
    ctx.obj["output_dir"] = output_dir
    ctx.obj["verbose"] = verbose

    if ctx.invoked_subcommand is None:
        if not no_banner:
            print_banner()
        click.echo(ctx.get_help())


# ---------------------------------------------------------------------------
# Register commands
# ---------------------------------------------------------------------------

def _register_commands() -> None:
    """Import and register all subcommands."""
    from src.cli.commands.ingest import ingest
    from src.cli.commands.validate import validate
    from src.cli.commands.transform import transform
    from src.cli.commands.anomaly_detect import anomaly_detect
    from src.cli.commands.governance import governance
    from src.cli.commands.lineage import lineage
    from src.cli.commands.audit import audit
    from src.cli.commands.report import report
    from src.cli.commands.pipeline_run import pipeline_run

    cli.add_command(ingest)
    cli.add_command(validate)
    cli.add_command(transform)
    cli.add_command(anomaly_detect, name="anomaly-detect")
    cli.add_command(governance)
    cli.add_command(lineage)
    cli.add_command(audit)
    cli.add_command(report)
    cli.add_command(pipeline_run, name="pipeline-run")


_register_commands()


# ---------------------------------------------------------------------------
# Error handler wrapper
# ---------------------------------------------------------------------------

def main() -> None:
    """Main entry point with top-level error handling."""
    try:
        cli(standalone_mode=False)
    except DataPipelineError as exc:
        print_error(exc.message, remediation=exc.remediation, details=exc.details)
        sys.exit(exc.exit_code)
    except click.ClickException as exc:
        exc.show()
        sys.exit(exc.exit_code)
    except click.exceptions.Abort:
        console_err.print("\n[yellow]Aborted.[/yellow]")
        sys.exit(130)
    except KeyboardInterrupt:
        console_err.print("\n[yellow]Interrupted.[/yellow]")
        sys.exit(130)


if __name__ == "__main__":
    main()

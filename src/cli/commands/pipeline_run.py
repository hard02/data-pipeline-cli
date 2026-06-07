"""pipeline-run command — execute the full end-to-end pipeline."""

from __future__ import annotations

import click

from src.cli.display import console, print_banner, print_error, print_pipeline_result
from src.common.config import load_config
from src.common.exceptions import DataPipelineError
from src.common.utils import generate_correlation_id
from src.persistence.database import get_database


@click.command("pipeline_run")
@click.argument("file", type=click.Path(exists=False))
@click.option("--config", "-c", default=None, help="Path to pipeline config YAML.")
@click.option("--owner", default="", help="Dataset owner.")
@click.option("--steward", default="", help="Data steward.")
@click.option("--domain", default="", help="Business domain.")
@click.option("--classification", default="internal",
              type=click.Choice(["public", "internal", "confidential", "restricted"]))
@click.option("--schema", default=None, help="Path to schema definition YAML.")
@click.option("--report-type", "report_types", multiple=True,
              default=["quality", "governance"],
              help="Report types to generate (repeatable).")
@click.option("--format", "report_formats", multiple=True,
              default=["markdown"],
              help="Report formats (repeatable).")
@click.option("--skip", "skip_steps", multiple=True,
              type=click.Choice(["ingest", "validate", "transform", "anomaly_detect",
                                 "governance", "lineage", "report"]),
              help="Pipeline stages to skip (repeatable).")
@click.option("--verbose", "-v", is_flag=True, default=False)
@click.pass_context
def pipeline_run(
    ctx: click.Context,
    file: str,
    config: str | None,
    owner: str,
    steward: str,
    domain: str,
    classification: str,
    schema: str | None,
    report_types: tuple[str, ...],
    report_formats: tuple[str, ...],
    skip_steps: tuple[str, ...],
    verbose: bool,
) -> None:
    """Execute the full end-to-end data pipeline.

    Runs all stages: Ingest → Validate → Transform → Anomaly Detect →
    Governance → Lineage → Report.

    \b
    Examples:
        datapipeline pipeline-run sales.csv
        datapipeline pipeline-run sales.csv --owner alice --steward bob
        datapipeline pipeline-run sales.csv --format html --report-type quality --report-type lineage
        datapipeline pipeline-run sales.csv --skip transform --skip anomaly_detect
    """
    print_banner()
    correlation_id = generate_correlation_id()
    config_path = config or (ctx.obj or {}).get("config_path")

    try:
        app_config = load_config(config_path)
        db = get_database(app_config.persistence.db_path)
        db.initialise()

        from src.observability.logger import PipelineLogger
        from src.pipeline.orchestrator import PipelineOrchestrator

        logger = PipelineLogger(
            module="cli.pipeline",
            correlation_id=correlation_id,
            console_logs=verbose,
        )

        orch = PipelineOrchestrator(
            config=app_config,
            db=db,
            logger=logger,
            skip_steps=list(skip_steps),
        )

        # Show live stage progress
        from src.common.models import PipelineStage
        all_stages = [s.value for s in PipelineStage if s.value not in skip_steps]

        with console.status("[bold cyan]Running pipeline...", spinner="dots"):
            result, summary = orch.run(
                file_path=file,
                schema_path=schema,
                owner=owner,
                steward=steward,
                domain=domain,
                classification=classification,
                report_types=list(report_types),
                report_formats=list(report_formats),
                correlation_id=correlation_id,
            )

        print_pipeline_result(result, summary)

        # Exit with error code on failure
        from src.common.models import PipelineStatus
        if result.status == PipelineStatus.FAILED:
            raise SystemExit(1)

    except DataPipelineError as exc:
        print_error(exc.message, remediation=exc.remediation, details=exc.details)
        raise SystemExit(exc.exit_code)
    except SystemExit:
        raise
    except Exception as exc:
        print_error(str(exc))
        raise SystemExit(1)

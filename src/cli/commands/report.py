"""report command — generate quality, governance, audit, and lineage reports."""

from __future__ import annotations

import click

from src.cli.display import console, print_banner, print_error, print_success, print_info
from src.common.config import load_config
from src.common.exceptions import DataPipelineError
from src.common.models import ReportFormat, ReportType
from src.common.utils import generate_correlation_id, get_actor
from src.persistence.database import get_database


@click.command("report")
@click.argument("file", type=click.Path(exists=False))
@click.option("--config", "-c", default=None)
@click.option("--type", "report_type", default="quality",
              type=click.Choice(["quality", "governance", "audit", "lineage", "all"]),
              show_default=True, help="Type of report to generate.")
@click.option("--format", "fmt", default="markdown",
              type=click.Choice(["json", "markdown", "html", "csv"]),
              show_default=True, help="Output format.")
@click.option("--output", "-o", default=None, help="Override output directory.")
@click.option("--open", "open_report", is_flag=True, default=False, help="Open report in browser (HTML).")
@click.option("--verbose", "-v", is_flag=True, default=False)
@click.pass_context
def report(
    ctx: click.Context,
    file: str,
    config: str | None,
    report_type: str,
    fmt: str,
    output: str | None,
    open_report: bool,
    verbose: bool,
) -> None:
    """Generate data quality, governance, audit, or lineage reports.

    \b
    Examples:
        datapipeline report sales.csv --type quality
        datapipeline report sales.csv --type governance --format html
        datapipeline report sales.csv --type all --format json
    """
    print_banner()
    correlation_id = generate_correlation_id()
    config_path = config or (ctx.obj or {}).get("config_path")

    try:
        app_config = load_config(config_path)
        if output:
            app_config.output.directory = output
        db = get_database(app_config.persistence.db_path)
        db.initialise()

        from src.observability.logger import PipelineLogger
        from src.persistence.repositories import AuditRepository, DatasetRepository, GovernanceRepository
        from src.ingestion.ingestor import DataIngestor
        from src.validation.engine import ValidationEngine
        from src.governance.engine import GovernanceEngine
        from src.lineage.engine import LineageEngine
        from src.reporting.engine import ReportingEngine

        logger = PipelineLogger(module="cli.report", correlation_id=correlation_id, console_logs=verbose)
        audit_repo = AuditRepository(db)
        dataset_repo = DatasetRepository(db)
        gov_repo = GovernanceRepository(db)

        ingestor = DataIngestor(db=db, audit_repo=audit_repo, dataset_repo=dataset_repo, logger=logger)

        with console.status("[bold cyan]Loading and validating dataset...", spinner="dots"):
            dataset, df = ingestor.ingest(file_path=file, config=app_config,
                                           correlation_id=correlation_id, actor=get_actor())
            val_engine = ValidationEngine(config=app_config, db=db, logger=logger)
            val_report = val_engine.validate(df=df, dataset=dataset, schema_path=None,
                                              correlation_id=correlation_id)

        gov_record = gov_repo.find_by_dataset(dataset.dataset_id)
        if not gov_record:
            gov_engine = GovernanceEngine(config=app_config, db=db, logger=logger)
            gov_record = gov_engine.run(dataset=dataset, correlation_id=correlation_id)

        audit_events = audit_repo.query(correlation_id=correlation_id, limit=200)
        lin_engine = LineageEngine(config=app_config, db=db, logger=logger)
        lineage_graph = lin_engine.get_lineage_graph(dataset.dataset_id)
        lineage_records = lin_engine.tracker.get_lineage_chain(dataset.dataset_id)

        reporting_engine = ReportingEngine(config=app_config, db=db, logger=logger)
        report_fmt = ReportFormat(fmt)

        types_to_generate = [report_type] if report_type != "all" else ["quality", "governance", "audit", "lineage"]
        generated: list[str] = []

        for rt_str in types_to_generate:
            rt = ReportType(rt_str)
            with console.status(f"[bold cyan]Generating {rt_str} report ({fmt})...", spinner="dots"):
                meta = reporting_engine.generate(
                    report_type=rt,
                    format=report_fmt,
                    dataset=dataset,
                    validation_report=val_report,
                    gov_record=gov_record,
                    audit_events=audit_events,
                    lineage_graph=lineage_graph,
                    lineage_records=lineage_records,
                    correlation_id=correlation_id,
                )
            generated.append(meta.content_path)
            print_info(f"{rt_str.capitalize()} report: {meta.content_path}")

        if open_report and fmt == "html" and generated:
            import subprocess, os
            subprocess.Popen(["xdg-open", generated[-1]])

        print_success(f"{len(generated)} report(s) generated successfully.")

    except DataPipelineError as exc:
        print_error(exc.message, remediation=exc.remediation, details=exc.details)
        raise SystemExit(exc.exit_code)
    except Exception as exc:
        print_error(str(exc))
        raise SystemExit(1)

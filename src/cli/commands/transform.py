"""transform command — apply configured transformations to a dataset."""

from __future__ import annotations

import click

from src.cli.display import console, print_banner, print_error, print_success, print_info
from src.common.config import load_config
from src.common.exceptions import DataPipelineError
from src.common.utils import generate_correlation_id, get_actor
from src.persistence.database import get_database


@click.command("transform")
@click.argument("file", type=click.Path(exists=False))
@click.option("--config", "-c", default=None, help="Path to pipeline config YAML.")
@click.option("--output", "-o", default=None, help="Override output path for transformed CSV.")
@click.option("--list-transforms", is_flag=True, default=False, help="List all available transforms.")
@click.option("--verbose", "-v", is_flag=True, default=False)
@click.pass_context
def transform(
    ctx: click.Context,
    file: str,
    config: str | None,
    output: str | None,
    list_transforms: bool,
    verbose: bool,
) -> None:
    """Apply configured data transformations to a CSV dataset.

    Transformations are defined in configs/pipeline_config.yaml under the
    'transformation.steps' key.

    \b
    Examples:
        datapipeline transform sales.csv
        datapipeline transform sales.csv --list-transforms
    """
    print_banner()

    if list_transforms:
        from src.transformation.registry import TransformRegistry
        transforms = TransformRegistry.list_transforms()
        print_info(f"Available transforms ({len(transforms)}):")
        for t in transforms:
            click.echo(f"  • {t}")
        return

    correlation_id = generate_correlation_id()
    config_path = config or (ctx.obj or {}).get("config_path")

    try:
        app_config = load_config(config_path)
        db = get_database(app_config.persistence.db_path)
        db.initialise()

        from src.observability.logger import PipelineLogger
        from src.persistence.repositories import AuditRepository, DatasetRepository
        from src.ingestion.ingestor import DataIngestor
        from src.transformation.engine import TransformationEngine

        logger = PipelineLogger(module="cli.transform", correlation_id=correlation_id, console_logs=verbose)
        audit_repo = AuditRepository(db)
        dataset_repo = DatasetRepository(db)

        ingestor = DataIngestor(db=db, audit_repo=audit_repo, dataset_repo=dataset_repo, logger=logger)

        with console.status("[bold cyan]Loading dataset...", spinner="dots"):
            dataset, df = ingestor.ingest(file_path=file, config=app_config,
                                           correlation_id=correlation_id, actor=get_actor())

        steps = app_config.transformation.steps
        if not steps:
            print_info("No transformation steps defined in config. Add steps under 'transformation.steps'.")
            return

        with console.status(f"[bold cyan]Applying {len(steps)} transformation(s)...", spinner="dots"):
            engine = TransformationEngine(config=app_config, db=db, logger=logger)
            _, run = engine.transform(df=df, dataset=dataset, steps=steps, correlation_id=correlation_id)

        from rich.table import Table
        from rich import box
        table = Table(title="Transformation Steps", box=box.ROUNDED, border_style="green", header_style="bold green")
        table.add_column("Step")
        table.add_column("Transform")
        table.add_column("Status")
        table.add_column("Rows Affected", justify="right")

        for i, step in enumerate(run.steps):
            from src.cli.display import status_badge
            table.add_row(
                str(i + 1),
                step.transform_name,
                status_badge(step.status.value == "success"),
                str(step.rows_affected),
            )
        console.print(table)

        print_success(f"Transformations complete. Output: {run.output_path}")

    except DataPipelineError as exc:
        print_error(exc.message, remediation=exc.remediation, details=exc.details)
        raise SystemExit(exc.exit_code)
    except Exception as exc:
        print_error(str(exc))
        raise SystemExit(1)

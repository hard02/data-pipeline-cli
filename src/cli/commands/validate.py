"""validate command — run schema and quality validation on a dataset."""

from __future__ import annotations

import click

from src.cli.display import console, print_banner, print_error, print_validation_report, print_success, print_warning
from src.common.config import load_config
from src.common.exceptions import DataPipelineError
from src.common.utils import generate_correlation_id, get_actor
from src.persistence.database import get_database


@click.command("validate")
@click.argument("file", type=click.Path(exists=False))
@click.option("--config", "-c", default=None, help="Path to pipeline config YAML.")
@click.option("--schema", "-s", default=None, help="Path to schema definition YAML.")
@click.option("--strict", is_flag=True, default=False, help="Fail on any rule violation.")
@click.option("--format", "fmt", type=click.Choice(["table", "json"]), default="table")
@click.option("--verbose", "-v", is_flag=True, default=False)
@click.pass_context
def validate(
    ctx: click.Context,
    file: str,
    config: str | None,
    schema: str | None,
    strict: bool,
    fmt: str,
    verbose: bool,
) -> None:
    """Run schema and quality validation on a CSV dataset.

    \b
    Examples:
        datapipeline validate sales.csv
        datapipeline validate sales.csv --schema configs/schema_definitions/sales_schema.yaml
        datapipeline validate sales.csv --strict
    """
    print_banner()
    correlation_id = generate_correlation_id()
    config_path = config or (ctx.obj or {}).get("config_path")

    try:
        app_config = load_config(config_path)
        db = get_database(app_config.persistence.db_path)
        db.initialise()

        from src.observability.logger import PipelineLogger
        from src.persistence.repositories import AuditRepository, DatasetRepository
        from src.ingestion.ingestor import DataIngestor
        from src.validation.engine import ValidationEngine

        logger = PipelineLogger(module="cli.validate", correlation_id=correlation_id, console_logs=verbose)
        audit_repo = AuditRepository(db)
        dataset_repo = DatasetRepository(db)

        ingestor = DataIngestor(db=db, audit_repo=audit_repo, dataset_repo=dataset_repo, logger=logger)

        with console.status("[bold cyan]Loading dataset...", spinner="dots"):
            dataset, df = ingestor.ingest(
                file_path=file,
                config=app_config,
                correlation_id=correlation_id,
                actor=get_actor(),
            )

        with console.status("[bold cyan]Running validation rules...", spinner="dots"):
            engine = ValidationEngine(config=app_config, db=db, logger=logger)
            report = engine.validate(
                df=df,
                dataset=dataset,
                schema_path=schema,
                correlation_id=correlation_id,
            )

        if fmt == "json":
            from src.cli.display import print_json
            print_json(report.model_dump(mode="json"))
        else:
            print_validation_report(report)

        if not report.passed:
            if strict:
                from src.common.exceptions import StrictValidationFailureError
                exc = StrictValidationFailureError(report.rules_failed)
                print_error(exc.message, remediation=exc.remediation)
                raise SystemExit(exc.exit_code)
            else:
                print_warning(f"{report.rules_failed} rule(s) failed. Use --strict to enforce hard failure.")
        else:
            print_success("All validation rules passed.")

    except DataPipelineError as exc:
        print_error(exc.message, remediation=exc.remediation, details=exc.details)
        raise SystemExit(exc.exit_code)
    except SystemExit:
        raise
    except Exception as exc:
        print_error(str(exc))
        raise SystemExit(1)

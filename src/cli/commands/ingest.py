"""ingest command — load a CSV dataset into the pipeline."""

from __future__ import annotations

import click

from src.cli.display import console, print_banner, print_dataset_info, print_error, print_success
from src.common.config import load_config
from src.common.exceptions import DataPipelineError
from src.common.utils import get_actor, get_session_id, generate_correlation_id
from src.persistence.database import get_database


@click.command("ingest")
@click.argument("file", type=click.Path(exists=False))
@click.option("--config", "-c", default=None, help="Path to pipeline config YAML.")
@click.option("--owner", default="", help="Dataset owner identifier.")
@click.option("--steward", default="", help="Data steward identifier.")
@click.option("--domain", default="", help="Business domain tag.")
@click.option("--tag", "tags", multiple=True, help="Tags to attach (repeatable).")
@click.option("--verbose", "-v", is_flag=True, default=False)
@click.pass_context
def ingest(
    ctx: click.Context,
    file: str,
    config: str | None,
    owner: str,
    steward: str,
    domain: str,
    tags: tuple[str, ...],
    verbose: bool,
) -> None:
    """Ingest a CSV dataset into the pipeline.

    \b
    Examples:
        datapipeline ingest sales.csv
        datapipeline ingest sales.csv --owner alice --steward bob --domain retail
    """
    print_banner()
    correlation_id = generate_correlation_id()
    config_path = config or (ctx.obj or {}).get("config_path")

    try:
        app_config = load_config(config_path)
        db = get_database(app_config.persistence.db_path)
        db.initialise()

        from src.observability.logger import PipelineLogger
        from src.persistence.repositories import AuditRepository, DatasetRepository, GovernanceRepository
        from src.ingestion.ingestor import DataIngestor

        logger = PipelineLogger(module="cli.ingest", correlation_id=correlation_id, console_logs=verbose)

        audit_repo = AuditRepository(db)
        dataset_repo = DatasetRepository(db)
        gov_repo = GovernanceRepository(db)

        ingestor = DataIngestor(db=db, audit_repo=audit_repo, dataset_repo=dataset_repo, logger=logger)

        with console.status("[bold cyan]Ingesting dataset...", spinner="dots"):
            dataset, _ = ingestor.ingest(
                file_path=file,
                config=app_config,
                correlation_id=correlation_id,
                actor=get_actor(),
            )

        # Optionally save governance metadata if provided
        if owner or steward or domain:
            from src.governance.engine import GovernanceEngine
            gov_engine = GovernanceEngine(config=app_config, db=db, logger=logger)
            gov_engine.run(
                dataset=dataset,
                correlation_id=correlation_id,
                owner=owner,
                steward=steward,
                domain=domain,
            )

        print_dataset_info(dataset)
        print_success(f"Dataset ingested successfully. ID: {dataset.dataset_id}")

    except DataPipelineError as exc:
        print_error(exc.message, remediation=exc.remediation, details=exc.details)
        raise SystemExit(exc.exit_code)
    except Exception as exc:
        print_error(str(exc))
        raise SystemExit(1)

"""lineage command — inspect data lineage for a dataset."""

from __future__ import annotations

import click

from src.cli.display import console, print_banner, print_error, print_lineage_graph, print_info
from src.common.config import load_config
from src.common.exceptions import DataPipelineError
from src.common.utils import generate_correlation_id
from src.persistence.database import get_database


@click.command("lineage")
@click.argument("file_or_id")
@click.option("--config", "-c", default=None)
@click.option("--format", "fmt", type=click.Choice(["table", "json", "mermaid"]), default="table")
@click.option("--verbose", "-v", is_flag=True, default=False)
@click.pass_context
def lineage(
    ctx: click.Context,
    file_or_id: str,
    config: str | None,
    fmt: str,
    verbose: bool,
) -> None:
    """Inspect data lineage graph for a dataset.

    FILE_OR_ID can be a CSV file path or a dataset_id UUID.

    \b
    Examples:
        datapipeline lineage sales.csv
        datapipeline lineage a1b2c3d4-...
        datapipeline lineage sales.csv --format mermaid
    """
    print_banner()
    correlation_id = generate_correlation_id()
    config_path = config or (ctx.obj or {}).get("config_path")

    try:
        app_config = load_config(config_path)
        db = get_database(app_config.persistence.db_path)
        db.initialise()

        from src.observability.logger import PipelineLogger
        from src.lineage.engine import LineageEngine
        from src.persistence.repositories import DatasetRepository

        logger = PipelineLogger(module="cli.lineage", correlation_id=correlation_id, console_logs=verbose)
        dataset_repo = DatasetRepository(db)

        # Resolve dataset_id from file path or UUID
        dataset_id = file_or_id
        if not _is_uuid(file_or_id):
            # Try looking up by source path
            from pathlib import Path
            candidates = dataset_repo.find_by_source_path(str(Path(file_or_id).resolve()))
            if not candidates:
                candidates = dataset_repo.find_by_source_path(file_or_id)
            if candidates:
                dataset_id = candidates[0].dataset_id
            else:
                print_info(f"No previous ingestion found for '{file_or_id}'. Run 'datapipeline ingest' first.")
                return

        lin_engine = LineageEngine(config=app_config, db=db, logger=logger)
        graph = lin_engine.get_lineage_graph(dataset_id)

        if fmt == "json":
            from src.cli.display import print_json
            print_json(graph.to_dict())
        elif fmt == "mermaid":
            click.echo(graph.to_mermaid())
        else:
            print_lineage_graph(graph, dataset_id)

    except DataPipelineError as exc:
        print_error(exc.message, remediation=exc.remediation, details=exc.details)
        raise SystemExit(exc.exit_code)
    except Exception as exc:
        print_error(str(exc))
        raise SystemExit(1)


def _is_uuid(value: str) -> bool:
    import re
    pattern = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)
    return bool(pattern.match(value))

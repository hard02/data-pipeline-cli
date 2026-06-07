"""anomaly-detect command — run statistical anomaly detection on a dataset."""

from __future__ import annotations

import click

from src.cli.display import console, print_banner, print_anomaly_report, print_error, print_success
from src.common.config import load_config
from src.common.exceptions import DataPipelineError
from src.common.utils import generate_correlation_id, get_actor
from src.persistence.database import get_database


@click.command("anomaly_detect")
@click.argument("file", type=click.Path(exists=False))
@click.option("--config", "-c", default=None, help="Path to pipeline config YAML.")
@click.option("--zscore-threshold", type=float, default=None, help="Z-score threshold override.")
@click.option("--format", "fmt", type=click.Choice(["table", "json"]), default="table")
@click.option("--verbose", "-v", is_flag=True, default=False)
@click.pass_context
def anomaly_detect(
    ctx: click.Context,
    file: str,
    config: str | None,
    zscore_threshold: float | None,
    fmt: str,
    verbose: bool,
) -> None:
    """Run statistical anomaly detection on a CSV dataset.

    Detects: Z-score outliers, IQR outliers, null spikes, duplicate spikes,
    distribution drift, and volume anomalies.

    \b
    Examples:
        datapipeline anomaly-detect sales.csv
        datapipeline anomaly-detect sales.csv --zscore-threshold 2.5
    """
    print_banner()
    correlation_id = generate_correlation_id()
    config_path = config or (ctx.obj or {}).get("config_path")

    try:
        app_config = load_config(config_path)
        if zscore_threshold is not None:
            app_config.anomaly.zscore_threshold = zscore_threshold

        db = get_database(app_config.persistence.db_path)
        db.initialise()

        from src.observability.logger import PipelineLogger
        from src.persistence.repositories import AuditRepository, DatasetRepository
        from src.ingestion.ingestor import DataIngestor
        from src.anomaly.engine import AnomalyEngine

        logger = PipelineLogger(module="cli.anomaly", correlation_id=correlation_id, console_logs=verbose)
        audit_repo = AuditRepository(db)
        dataset_repo = DatasetRepository(db)

        ingestor = DataIngestor(db=db, audit_repo=audit_repo, dataset_repo=dataset_repo, logger=logger)

        with console.status("[bold cyan]Loading dataset...", spinner="dots"):
            dataset, df = ingestor.ingest(file_path=file, config=app_config,
                                           correlation_id=correlation_id, actor=get_actor())

        with console.status("[bold cyan]Running anomaly detectors...", spinner="dots"):
            engine = AnomalyEngine(config=app_config, db=db, logger=logger)
            report = engine.detect(df=df, dataset=dataset, correlation_id=correlation_id)

        if fmt == "json":
            from src.cli.display import print_json
            print_json(report.model_dump(mode="json"))
        else:
            print_anomaly_report(report)

        if report.has_critical:
            print_error("Critical anomalies detected. Investigate before proceeding.")
            raise SystemExit(1)
        elif report.total_findings == 0:
            print_success("No anomalies detected.")

    except DataPipelineError as exc:
        print_error(exc.message, remediation=exc.remediation, details=exc.details)
        raise SystemExit(exc.exit_code)
    except SystemExit:
        raise
    except Exception as exc:
        print_error(str(exc))
        raise SystemExit(1)

"""governance command — manage and inspect dataset governance metadata."""

from __future__ import annotations

import click

from src.cli.display import console, print_banner, print_error, print_governance_record, print_success, print_info
from src.common.config import load_config
from src.common.exceptions import DataPipelineError
from src.common.utils import generate_correlation_id, get_actor
from src.persistence.database import get_database


@click.command("governance")
@click.argument("file", type=click.Path(exists=False))
@click.option("--config", "-c", default=None)
@click.option("--owner", default="", help="Set dataset owner.")
@click.option("--steward", default="", help="Set data steward.")
@click.option("--domain", default="", help="Set business domain.")
@click.option("--classification", default="internal",
              type=click.Choice(["public", "internal", "confidential", "restricted"]))
@click.option("--lifecycle", default="active",
              type=click.Choice(["active", "archived", "deprecated", "deleted"]))
@click.option("--tag", "tags", multiple=True, help="Tags to attach.")
@click.option("--compliance", is_flag=True, default=False, help="Show compliance check.")
@click.option("--format", "fmt", type=click.Choice(["table", "json"]), default="table")
@click.option("--verbose", "-v", is_flag=True, default=False)
@click.pass_context
def governance(
    ctx: click.Context,
    file: str,
    config: str | None,
    owner: str,
    steward: str,
    domain: str,
    classification: str,
    lifecycle: str,
    tags: tuple[str, ...],
    compliance: bool,
    fmt: str,
    verbose: bool,
) -> None:
    """Manage dataset governance metadata (ownership, stewardship, classification).

    \b
    Examples:
        datapipeline governance sales.csv --owner alice --steward bob
        datapipeline governance sales.csv --compliance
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
        from src.governance.engine import GovernanceEngine
        from src.governance.stewardship import StewardshipService
        from src.persistence.repositories import GovernanceRepository

        logger = PipelineLogger(module="cli.governance", correlation_id=correlation_id, console_logs=verbose)
        audit_repo = AuditRepository(db)
        dataset_repo = DatasetRepository(db)
        gov_repo = GovernanceRepository(db)

        ingestor = DataIngestor(db=db, audit_repo=audit_repo, dataset_repo=dataset_repo, logger=logger)

        with console.status("[bold cyan]Loading dataset...", spinner="dots"):
            dataset, _ = ingestor.ingest(file_path=file, config=app_config,
                                          correlation_id=correlation_id, actor=get_actor())

        gov_engine = GovernanceEngine(config=app_config, db=db, logger=logger)

        with console.status("[bold cyan]Updating governance metadata...", spinner="dots"):
            gov_record = gov_engine.run(
                dataset=dataset,
                correlation_id=correlation_id,
                owner=owner or app_config.governance.owner,
                steward=steward or app_config.governance.steward,
                domain=domain or app_config.governance.domain,
                classification=classification,
            )

        compliance_info = None
        if compliance:
            svc = StewardshipService(gov_repo=gov_repo, logger=logger)
            compliance_info = svc.compliance_check(gov_record)

        if fmt == "json":
            from src.cli.display import print_json
            data = gov_record.model_dump(mode="json")
            if compliance_info:
                data["compliance"] = compliance_info
            print_json(data)
        else:
            print_governance_record(gov_record, compliance_info)

        print_success(f"Governance record saved. ID: {gov_record.governance_id}")

    except DataPipelineError as exc:
        print_error(exc.message, remediation=exc.remediation, details=exc.details)
        raise SystemExit(exc.exit_code)
    except Exception as exc:
        print_error(str(exc))
        raise SystemExit(1)

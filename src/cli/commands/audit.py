"""audit command — review the immutable audit log."""

from __future__ import annotations

from datetime import datetime

import click

from src.cli.display import console, print_banner, print_audit_table, print_error, print_info
from src.common.config import load_config
from src.common.exceptions import DataPipelineError
from src.persistence.database import get_database


@click.command("audit")
@click.option("--config", "-c", default=None)
@click.option("--from", "from_dt", default=None, help="Start datetime (ISO-8601, e.g. 2024-01-01).")
@click.option("--to", "to_dt", default=None, help="End datetime (ISO-8601).")
@click.option("--actor", default=None, help="Filter by actor name.")
@click.option("--command", "cmd", default=None, help="Filter by command name.")
@click.option("--outcome", default=None, type=click.Choice(["success", "failure", "partial"]))
@click.option("--correlation-id", default=None, help="Filter by correlation ID.")
@click.option("--limit", default=50, show_default=True, help="Maximum number of events to show.")
@click.option("--format", "fmt", type=click.Choice(["table", "json"]), default="table")
@click.option("--verify", is_flag=True, default=False, help="Verify event hashes for tampering.")
@click.pass_context
def audit(
    ctx: click.Context,
    config: str | None,
    from_dt: str | None,
    to_dt: str | None,
    actor: str | None,
    cmd: str | None,
    outcome: str | None,
    correlation_id: str | None,
    limit: int,
    fmt: str,
    verify: bool,
) -> None:
    """Review the immutable pipeline audit log.

    \b
    Examples:
        datapipeline audit
        datapipeline audit --limit 100 --actor alice
        datapipeline audit --from 2024-01-01 --outcome failure
        datapipeline audit --verify
    """
    print_banner()
    config_path = config or (ctx.obj or {}).get("config_path")

    try:
        app_config = load_config(config_path)
        db = get_database(app_config.persistence.db_path)
        db.initialise()

        from src.persistence.repositories import AuditRepository
        from src.audit.engine import AuditEngine
        from src.observability.logger import PipelineLogger

        logger = PipelineLogger(module="cli.audit", console_logs=False)
        audit_repo = AuditRepository(db)

        from_datetime = datetime.fromisoformat(from_dt) if from_dt else None
        to_datetime = datetime.fromisoformat(to_dt) if to_dt else None

        events = audit_repo.query(
            from_dt=from_datetime,
            to_dt=to_datetime,
            actor=actor,
            command=cmd,
            outcome=outcome,
            correlation_id=correlation_id,
            limit=limit,
        )

        if not events:
            print_info("No audit events found matching the specified filters.")
            return

        if verify:
            audit_engine = AuditEngine(config=app_config, db=db, logger=logger)
            tampered = [e for e in events if not audit_engine.verify_integrity(e)]
            if tampered:
                print_error(
                    f"{len(tampered)} event(s) failed integrity check!",
                    remediation="Audit log may have been tampered with. Investigate immediately.",
                )
            else:
                from src.cli.display import print_success
                print_success(f"All {len(events)} events passed integrity verification.")

        if fmt == "json":
            from src.cli.display import print_json
            print_json([e.model_dump(mode="json") for e in events])
        else:
            print_audit_table(events)

        total = audit_repo.count()
        print_info(f"Showing {len(events)} of {total} total audit events.")

    except DataPipelineError as exc:
        print_error(exc.message, remediation=exc.remediation, details=exc.details)
        raise SystemExit(exc.exit_code)
    except Exception as exc:
        print_error(str(exc))
        raise SystemExit(1)

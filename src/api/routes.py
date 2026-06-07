import os
import tempfile
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from src.api.dependencies import get_app_config, get_db_manager
from src.api.models import LineageResponse, PipelineRunResponse
from src.common.config import AppConfig
from src.common.models import PipelineStatus
from src.common.utils import generate_correlation_id
from src.persistence.database import DatabaseManager

router = APIRouter(prefix="/api/v1")


@router.post("/pipeline/run", response_model=PipelineRunResponse)
async def run_pipeline(
    file: UploadFile = File(..., description="The CSV dataset to process"),
    schema_file: UploadFile | None = File(None, description="Optional schema YAML definition"),
    owner: str = Form("", description="Dataset owner"),
    steward: str = Form("", description="Data steward"),
    domain: str = Form("", description="Business domain"),
    classification: str = Form("internal", description="Data classification"),
    report_types: str = Form("quality,governance,audit,lineage"),
    report_formats: str = Form("json,markdown,html"),
    config: AppConfig = Depends(get_app_config),
    db: DatabaseManager = Depends(get_db_manager),
):
    """Execute the data pipeline on the uploaded CSV file."""
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported.")

    correlation_id = generate_correlation_id()
    
    r_types = [r.strip() for r in report_types.split(",")] if report_types else ["quality", "governance", "audit", "lineage"]
    r_formats = [f.strip() for f in report_formats.split(",")] if report_formats else ["json", "markdown", "html"]

    # Save uploaded files to temp directory since our engine operates on file paths
    with tempfile.TemporaryDirectory() as temp_dir:
        file_path = os.path.join(temp_dir, file.filename)
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        schema_path = None
        if schema_file:
            schema_path = os.path.join(temp_dir, schema_file.filename)
            with open(schema_path, "wb") as f:
                content = await schema_file.read()
                f.write(content)

        from src.pipeline.orchestrator import PipelineOrchestrator
        from src.observability.logger import PipelineLogger

        logger = PipelineLogger(
            module="api.pipeline",
            correlation_id=correlation_id,
            console_logs=True,
        )

        orch = PipelineOrchestrator(config=config, db=db, logger=logger)

        try:
            result, _ = orch.run(
                file_path=file_path,
                schema_path=schema_path,
                owner=owner,
                steward=steward,
                domain=domain,
                classification=classification,
                report_types=r_types,
                report_formats=r_formats,
                correlation_id=correlation_id,
            )
        except Exception as e:
            logger.error("Pipeline run failed unhandled", error=str(e))
            raise HTTPException(status_code=500, detail=f"Pipeline execution failed: {str(e)}")

    if result.status == PipelineStatus.FAILED:
        # Returning a 400 Bad Request on pipeline failure might be better depending on design,
        # but returning the object as a 200 with "status": "failed" is more RESTful for jobs.
        pass

    return PipelineRunResponse(
        run_id=result.run_id,
        dataset_id=result.dataset_id,
        dataset_name=result.dataset_name,
        status=result.status.value,
        duration_ms=result.duration_ms,
        correlation_id=result.correlation_id,
        summary=result.summary,
        quality_score=result.quality_score.model_dump() if result.quality_score else {},
        report_paths=result.report_paths or {},
    )


@router.get("/datasets/{dataset_id}/lineage", response_model=LineageResponse)
def get_lineage(
    dataset_id: str,
    config: AppConfig = Depends(get_app_config),
    db: DatabaseManager = Depends(get_db_manager),
):
    """Retrieve the lineage graph for a given dataset ID."""
    from src.lineage.engine import LineageEngine
    from src.observability.logger import PipelineLogger

    logger = PipelineLogger(module="api.lineage")
    lin_engine = LineageEngine(config=config, db=db, logger=logger)
    
    try:
        graph = lin_engine.get_lineage_graph(dataset_id)
        
        edges = []
        for src, tgt, op in graph.get_edges():
            edges.append({"source": src, "target": tgt, "operation": op})
            
        return LineageResponse(
            dataset_id=dataset_id,
            nodes=graph.get_nodes(),
            edges=edges,
            mermaid_graph=graph.to_mermaid(),
        )
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Failed to retrieve lineage: {str(e)}")


@router.get("/audit")
def query_audit_log(
    limit: int = 50,
    actor: str | None = None,
    command: str | None = None,
    correlation_id: str | None = None,
    db: DatabaseManager = Depends(get_db_manager),
):
    """Retrieve the immutable audit ledger events."""
    from src.persistence.repositories import AuditRepository
    
    repo = AuditRepository(db)
    events = repo.query(
        limit=limit,
        actor=actor,
        command=command,
        correlation_id=correlation_id,
    )
    
    return {"events": [e.model_dump(mode="json") for e in events]}

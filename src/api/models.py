from __future__ import annotations

from typing import Any
from pydantic import BaseModel, ConfigDict


class PipelineRunResponse(BaseModel):
    """Response model for a successful pipeline execution."""
    
    run_id: str
    dataset_id: str
    dataset_name: str
    status: str
    duration_ms: float
    correlation_id: str
    summary: str
    quality_score: dict[str, float]
    report_paths: dict[str, str]

    model_config = ConfigDict(from_attributes=True)


class LineageResponse(BaseModel):
    """Response model for dataset lineage."""
    
    dataset_id: str
    nodes: list[str]
    edges: list[dict[str, str]]
    mermaid_graph: str

    model_config = ConfigDict(from_attributes=True)

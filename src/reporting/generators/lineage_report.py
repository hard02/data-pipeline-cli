"""
DataPipeline CLI — Lineage Report Generator

Builds a structured lineage report dictionary from a Dataset, LineageGraph,
and list of LineageRecord edges. Includes a Mermaid diagram, stage timeline,
and edge table.
"""

from __future__ import annotations

from typing import Any

from src.common.models import Dataset, LineageRecord
from src.lineage.graph import LineageGraph


class LineageReportGenerator:
    """Generates lineage report data from a LineageGraph and its records.

    Produces a report dictionary suitable for rendering in any format,
    including a Mermaid diagram string for visual representation in
    Markdown or HTML documents.
    """

    def generate(
        self,
        dataset: Dataset,
        graph: LineageGraph,
        records: list[LineageRecord],
    ) -> dict[str, Any]:
        """Generate the lineage report dictionary.

        Args:
            dataset: The source (ingested) dataset.
            graph: LineageGraph built from lineage records.
            records: Raw LineageRecord list for detailed edge table.

        Returns:
            Report dictionary with keys:
                - ``report_type``: "lineage"
                - ``source_dataset``: Source dataset metadata.
                - ``stages``: Ordered list of stages found in the graph.
                - ``transformation_count``: Number of transform edges.
                - ``lineage_depth``: Maximum depth of the graph.
                - ``mermaid_diagram``: Mermaid flowchart definition string.
                - ``edges_list``: Detailed list of edge dicts.
                - ``nodes_list``: All node IDs in the graph.
                - ``graph_summary``: High-level graph statistics.
        """
        # Extract stages from records
        stages_seen: list[str] = []
        stages_order: dict[str, int] = {}
        for rec in sorted(records, key=lambda r: r.executed_at):
            stage_val = rec.stage.value if rec.stage else rec.operation
            if stage_val and stage_val not in stages_order:
                stages_order[stage_val] = len(stages_order)
                stages_seen.append(stage_val)

        # Count transformation edges
        transform_count = sum(
            1 for rec in records
            if rec.operation in ("transform", "transformation") or (
                rec.stage and "transform" in rec.stage.value
            )
        )

        # Build edges list for the report
        edges_list: list[dict[str, Any]] = [
            {
                "lineage_id": rec.lineage_id,
                "source": rec.source_dataset_id,
                "target": rec.target_dataset_id,
                "operation": rec.operation,
                "stage": rec.stage.value if rec.stage else "",
                "executed_by": rec.executed_by,
                "executed_at": rec.executed_at.isoformat(),
                "params": rec.operation_params,
            }
            for rec in sorted(records, key=lambda r: r.executed_at)
        ]

        # Mermaid diagram
        mermaid = graph.to_mermaid()

        # Graph summary
        graph_dict = graph.to_dict()

        report: dict[str, Any] = {
            "report_type": "lineage",
            "source_dataset": {
                "dataset_id": dataset.dataset_id,
                "name": dataset.name,
                "source_path": dataset.source_path,
                "version": dataset.version,
                "row_count": dataset.row_count,
                "ingested_at": dataset.ingested_at.isoformat(),
                "correlation_id": dataset.correlation_id,
            },
            "stages": stages_seen,
            "transformation_count": transform_count,
            "lineage_depth": graph.get_depth(),
            "mermaid_diagram": mermaid,
            "edges_list": edges_list,
            "nodes_list": graph.get_nodes(),
            "graph_summary": {
                "node_count": graph_dict["node_count"],
                "edge_count": graph_dict["edge_count"],
                "depth": graph_dict["depth"],
            },
        }
        return report

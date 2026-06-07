"""
DataPipeline CLI — Lineage Graph

In-memory graph representation of dataset lineage built from a list of
LineageRecord edges. Provides adjacency access, Mermaid diagram generation,
and depth computation for visual and programmatic analysis.
"""

from __future__ import annotations

from collections import deque
from typing import Any

from src.common.models import LineageRecord


class LineageGraph:
    """Immutable in-memory graph built from a list of LineageRecord edges.

    Represents the data lineage as a directed graph where each node is a
    dataset ID and each edge is an operation connecting source to target.
    The graph can be serialised to a plain dictionary (JSON-compatible) or
    rendered as a Mermaid flowchart for documentation and display.

    Args:
        records: List of LineageRecord instances forming the graph edges.
    """

    def __init__(self, records: list[LineageRecord]) -> None:
        self._records: list[LineageRecord] = list(records)
        # adjacency: source_id -> list of (target_id, operation)
        self._adj: dict[str, list[tuple[str, str]]] = {}
        # reverse adjacency: target_id -> list of source_ids
        self._rev_adj: dict[str, list[str]] = {}
        self._nodes: set[str] = set()
        self._build()

    # ------------------------------------------------------------------
    # Graph construction
    # ------------------------------------------------------------------

    def _build(self) -> None:
        """Populate the adjacency structures from the record list."""
        for rec in self._records:
            src = rec.source_dataset_id
            tgt = rec.target_dataset_id
            op = rec.operation

            self._nodes.add(src)
            self._nodes.add(tgt)

            if src not in self._adj:
                self._adj[src] = []
            self._adj[src].append((tgt, op))

            if tgt not in self._rev_adj:
                self._rev_adj[tgt] = []
            self._rev_adj[tgt].append(src)

    # ------------------------------------------------------------------
    # Public accessors
    # ------------------------------------------------------------------

    def get_nodes(self) -> list[str]:
        """Return all dataset IDs (nodes) present in the graph.

        Returns:
            Sorted list of dataset ID strings.
        """
        return sorted(self._nodes)

    def get_edges(self) -> list[tuple[str, str, str]]:
        """Return all edges as (source_id, target_id, operation) tuples.

        Returns:
            List of 3-tuples in the order the records were provided.
        """
        return [
            (rec.source_dataset_id, rec.target_dataset_id, rec.operation)
            for rec in self._records
        ]

    def to_dict(self) -> dict[str, Any]:
        """Serialise the graph to a JSON-compatible dictionary.

        Returns:
            Dictionary with keys:
                - ``nodes``: sorted list of dataset ID strings.
                - ``edges``: list of dicts with source, target, operation, stage,
                  lineage_id, executed_at, executed_by.
                - ``node_count``: total number of nodes.
                - ``edge_count``: total number of edges.
                - ``depth``: maximum path length from any root node.
        """
        return {
            "nodes": self.get_nodes(),
            "edges": [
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
                for rec in self._records
            ],
            "node_count": len(self._nodes),
            "edge_count": len(self._records),
            "depth": self.get_depth(),
        }

    def to_mermaid(self) -> str:
        """Render the lineage graph as a Mermaid flowchart definition.

        Nodes are labelled with truncated dataset IDs. Edges are annotated
        with the operation name. The result can be embedded in Markdown
        or HTML documentation between mermaid fenced code blocks.

        Returns:
            A Mermaid ``flowchart LR`` definition string.
        """
        lines: list[str] = ["flowchart LR"]

        # Build stable short labels for node IDs (first 8 chars)
        node_list = self.get_nodes()
        node_label: dict[str, str] = {}
        for node in node_list:
            short = node[:8].replace("-", "")
            label = f'N{short}["{node[:12]}..."]'
            node_label[node] = f"N{short}"
            lines.append(f"    {label}")

        for rec in self._records:
            src_var = node_label.get(rec.source_dataset_id, rec.source_dataset_id[:8])
            tgt_var = node_label.get(rec.target_dataset_id, rec.target_dataset_id[:8])
            op = rec.operation.replace('"', "'")
            lines.append(f'    {src_var} -->|"{op}"| {tgt_var}')

        return "\n".join(lines)

    def get_depth(self) -> int:
        """Compute the maximum path length from any root node to any leaf.

        Uses BFS from each root (node with no incoming edges). Returns 0
        for an empty graph, 1 for a single-edge graph.

        Returns:
            Integer depth of the deepest path in the graph.
        """
        if not self._records:
            return 0

        # Roots = nodes that have no incoming edges
        all_targets = {rec.target_dataset_id for rec in self._records}
        roots = [n for n in self._nodes if n not in all_targets]

        if not roots:
            # Cycle or all nodes are targets; fall back to node count - 1
            return max(0, len(self._nodes) - 1)

        max_depth = 0
        for root in roots:
            depth = self._bfs_depth(root)
            if depth > max_depth:
                max_depth = depth

        return max_depth

    def _bfs_depth(self, start: str) -> int:
        """BFS from *start* and return the maximum depth reached."""
        queue: deque[tuple[str, int]] = deque([(start, 0)])
        visited: set[str] = {start}
        max_d = 0
        while queue:
            node, d = queue.popleft()
            if d > max_d:
                max_d = d
            for neighbour, _ in self._adj.get(node, []):
                if neighbour not in visited:
                    visited.add(neighbour)
                    queue.append((neighbour, d + 1))
        return max_d

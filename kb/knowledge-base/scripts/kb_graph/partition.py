"""Physical partitioning by project (KB_GRAPH_UPGRADE_PLAN.md §1).

A partition holds every node owned by the project plus copies of the shared category nodes
(runtime:*, gcp:*, intg:*, dev:*, doc:*) its edges touch. An edge whose endpoints belong to two
different projects is refused — isolation is a build-time invariant, not a query-time filter.
"""
from __future__ import annotations

from . import ids
from .schema import Graph


def partition(graph: Graph) -> tuple[dict[str, Graph], list[str]]:
    parts: dict[str, Graph] = {}
    errors: list[str] = []
    for node in graph.nodes.values():
        owner = ids.project_of(node.id)
        if owner is not None:
            parts.setdefault(owner, Graph()).add_node(node)
    for edge in graph.edges:
        src_owner, dst_owner = ids.project_of(edge.src), ids.project_of(edge.dst)
        if src_owner is not None and dst_owner is not None and src_owner != dst_owner:
            errors.append(f"cross-project edge refused: {edge.src} -{edge.type}-> {edge.dst}")
            continue
        owner = src_owner if src_owner is not None else dst_owner
        if owner is None:
            errors.append(f"edge between two shared nodes has no partition: {edge.src} -{edge.type}-> {edge.dst}")
            continue
        part = parts.setdefault(owner, Graph())
        for node_id in (edge.src, edge.dst):
            if ids.project_of(node_id) is None and node_id in graph.nodes:
                part.add_node(graph.nodes[node_id])
        part.add_edge(edge)
    return parts, errors

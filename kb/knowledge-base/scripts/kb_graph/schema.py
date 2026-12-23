"""Graph file schema (KB_GRAPH_SPEC.md §2) and a deterministic JSON writer."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date

SCHEMA_VERSION = 1


@dataclass
class Evidence:
    file: str
    line: int | None = None
    source_url: str | None = None
    verification: str | None = None
    commit: str | None = None


@dataclass
class Node:
    id: str
    type: str
    label: str
    layer: str
    props: dict = field(default_factory=dict)
    evidence: Evidence | None = None


@dataclass
class Edge:
    src: str
    dst: str
    type: str
    props: dict = field(default_factory=dict)
    evidence: Evidence | None = None


def _merge_list(a: list, b: list) -> list:
    out = list(a)
    for item in b:
        if item not in out:
            out.append(item)
    return out


class Graph:
    """Node/edge container.

    Same id + same type → merge (first evidence wins, missing scalar props filled, list props unioned).
    Same id + different type → recorded in .errors (spec §6: duplicate id is a build error).
    Edges are unique per (src, type, dst).
    """

    def __init__(self):
        self.nodes: dict[str, Node] = {}
        self._edges: dict[tuple, Edge] = {}
        self.errors: list[str] = []

    def add_node(self, node: Node) -> Node:
        cur = self.nodes.get(node.id)
        if cur is None:
            self.nodes[node.id] = node
            return node
        if cur.type != node.type:
            self.errors.append(f"duplicate id with conflicting type: {node.id} ({cur.type} vs {node.type})")
            return cur
        for key, value in node.props.items():
            if key not in cur.props or cur.props[key] in (None, "", []):
                cur.props[key] = value
            elif isinstance(cur.props[key], list) and isinstance(value, list):
                cur.props[key] = _merge_list(cur.props[key], value)
        if cur.evidence is None:
            cur.evidence = node.evidence
        return cur

    def add_edge(self, edge: Edge) -> Edge:
        return self._edges.setdefault((edge.src, edge.type, edge.dst), edge)

    @property
    def edges(self) -> list[Edge]:
        return list(self._edges.values())

    def count_types(self) -> tuple[dict[str, int], dict[str, int]]:
        node_types: dict[str, int] = {}
        edge_types: dict[str, int] = {}
        for node in self.nodes.values():
            node_types[node.type] = node_types.get(node.type, 0) + 1
        for edge in self.edges:
            edge_types[edge.type] = edge_types.get(edge.type, 0) + 1
        return node_types, edge_types

    def to_dict(self, *, layer: str, generated_at: str, generator: str, generated_from: str | None = None) -> dict:
        nodes = [asdict(n) for n in sorted(self.nodes.values(), key=lambda n: n.id)]
        edges = [asdict(e) for e in sorted(self.edges, key=lambda e: (e.src, e.type, e.dst))]
        node_types, edge_types = self.count_types()
        return {
            "schema_version": SCHEMA_VERSION,
            "layer": layer,
            "generated_at": generated_at,
            "generated_from": generated_from,
            "generator": generator,
            "stats": {"nodes": len(nodes), "edges": len(edges),
                      "node_types": dict(sorted(node_types.items())),
                      "edge_types": dict(sorted(edge_types.items()))},
            "nodes": nodes,
            "edges": edges,
        }


def _json_default(value):
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def dumps(doc: dict) -> str:
    """Byte-stable serialisation: sorted keys, fixed indent, trailing newline."""
    return json.dumps(doc, sort_keys=True, ensure_ascii=False, indent=1, default=_json_default) + "\n"

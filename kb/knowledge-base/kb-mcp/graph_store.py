"""Partition loader for the kb-graph MCP server.

_global.json (knowledge layer, all projects) loads at start; <project>.json partitions load lazily on first use
and reload when their mtime changes. Each partition is a networkx MultiDiGraph (edge key = edge type).
Freshness: a partition's code graphs carry generated_from; when the repo is configured locally we compare it
with `git rev-parse HEAD` → code_graph_stale true/false, otherwise "unknown".
"""
from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

import networkx as nx


@dataclass
class Partition:
    slug: str
    path: Path
    mtime: float
    doc: dict
    graph: nx.MultiDiGraph
    nodes: dict[str, dict]
    label_index: dict[str, list[str]] = field(default_factory=dict)

    @property
    def code_graphs(self) -> dict:
        return self.doc.get("code_graphs") or {}


def _build(slug: str, path: Path) -> Partition:
    doc = json.loads(path.read_text(encoding="utf-8"))
    graph = nx.MultiDiGraph()
    nodes: dict[str, dict] = {}
    label_index: dict[str, list[str]] = {}
    for node in doc.get("nodes", []):
        nodes[node["id"]] = node
        graph.add_node(node["id"], type=node["type"], layer=node.get("layer"))
        label = str(node.get("label", "")).lower()
        label_index.setdefault(label, []).append(node["id"])
    for edge in doc.get("edges", []):
        graph.add_edge(edge["src"], edge["dst"], key=edge["type"], props=edge.get("props") or {}, evidence=edge.get("evidence"))
    return Partition(slug=slug, path=path, mtime=path.stat().st_mtime, doc=doc, graph=graph, nodes=nodes, label_index=label_index)


class GraphStore:
    def __init__(self, graph_dir: Path, repos: dict[str, str] | None = None, kb_root: Path | None = None):
        self.graph_dir = Path(graph_dir)
        self.kb_root = Path(kb_root) if kb_root else self.graph_dir.parent.parent
        self.repos = {k: str(Path(v).expanduser()) for k, v in (repos or {}).items()}
        self._parts: dict[str, Partition] = {}
        self._head_cache: dict[str, tuple[float, str | None]] = {}

    # ---- partitions
    def projects(self) -> list[str]:
        return sorted(p.stem for p in self.graph_dir.glob("*.json") if p.stem != "_global")

    def get(self, slug: str) -> Partition | None:
        """slug "*" or "_global" → the knowledge-only global graph."""
        key = "_global" if slug in ("*", "_global", "", None) else slug
        path = self.graph_dir / f"{key}.json"
        if not path.is_file():
            return None
        current = self._parts.get(key)
        mtime = path.stat().st_mtime
        if current is None or current.mtime != mtime:
            current = _build(key, path)
            self._parts[key] = current
        return current

    def global_graph(self) -> Partition | None:
        return self.get("_global")

    # ---- freshness
    def repo_head(self, project: str, component: str) -> str | None:
        key = f"{project}/{component}"
        path = self.repos.get(key)
        if not path:
            return None
        cached = self._head_cache.get(key)
        if cached and time.time() - cached[0] < 30:
            return cached[1]
        try:
            result = subprocess.run(["git", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5)
            head = result.stdout.strip() if result.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            head = None
        self._head_cache[key] = (time.time(), head)
        return head

    def stale_info(self, part: Partition) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for comp, info in part.code_graphs.items():
            graph_head = info.get("generated_from")
            repo_head = self.repo_head(part.slug, comp)
            if graph_head and repo_head:
                stale: bool | str = graph_head != repo_head
            else:
                stale = "unknown"
            out[comp] = {"code_graph_stale": stale, "graph_head": (graph_head or "")[:7] or None,
                         "repo_head": (repo_head or "")[:7] or None, "dirty": info.get("dirty", False)}
        return out

    # ---- KB doc staleness: any file under projects/ or shared/ newer than _global.json means build_index.py was not run
    def kb_index_stale(self) -> dict | None:
        target = self.graph_dir / "_global.json"
        if not target.is_file():
            return {"kb_index_stale": True, "reason": "_global.json missing — run scripts/kb_refresh.py"}
        built = target.stat().st_mtime
        newest, newest_path = 0.0, None
        for folder in ("projects", "shared"):
            base = self.kb_root / folder
            if not base.is_dir():
                continue
            for path in base.rglob("*"):
                if path.is_file() and path.suffix in (".md", ".yaml", ".yml"):
                    mtime = path.stat().st_mtime
                    if mtime > newest:
                        newest, newest_path = mtime, path
        if newest > built + 1:
            return {"kb_index_stale": True, "newest_kb_file": str(newest_path.relative_to(self.kb_root)),
                    "hint": "KB docs changed after the last build — run scripts/kb_refresh.py (or build_index.py)"}
        return None

    def sqlite_path(self, slug: str) -> Path | None:
        key = "_global" if slug in ("*", "_global", "", None) else slug
        path = self.graph_dir / f"{key}.sqlite"
        return path if path.is_file() else None

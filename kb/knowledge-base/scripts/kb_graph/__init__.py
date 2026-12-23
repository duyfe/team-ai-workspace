"""KB Graph layer — derive-only graph built from validated frontmatter (knowledge layer),
partitioned per project (KB_GRAPH_SPEC.md, KB_GRAPH_UPGRADE_PLAN.md §1).

Entry point used by build_index.py: build_graph_outputs().
"""
from __future__ import annotations

from pathlib import Path

from .knowledge import KnowledgeBuilder
from .merge import merge_project
from .partition import partition
from .report import build_report
from .schema import dumps
from .sqlite_out import write_sqlite

GENERATOR = "build_index.py"  # no kb-commit suffix: keeps JSON stable across commits when the graph did not change


def build_graph_outputs(index: dict, kb_root: Path, out_dir: Path, generated_at: str) -> list[str]:
    """Build knowledge graph + per-project partitions and write them under out_dir.

    Returns a list of error strings; nothing is written when errors exist.
    Files written: _global.json (knowledge layer, all projects), <project>.json (partition),
    _build-report.md (counts + notes). Partition files of projects no longer in the index are removed.
    """
    builder = KnowledgeBuilder(index, kb_root)
    graph = builder.build()
    parts, part_errors = partition(graph)
    errors = graph.errors + part_errors
    if errors:
        return errors

    # Merge code graphs (graph/code/<slug>--*.json) into each partition and derive bridge edges (G3).
    merge_reports: dict[str, dict] = {}
    for slug, part in parts.items():
        merge_reports[slug] = merge_project(slug, part, graph, kb_root, builder.notes)
    _, foreign = partition(graph)  # knowledge layer is still clean
    errors = foreign + [e for part in parts.values() for e in part.errors]
    if errors:
        return errors

    out_dir.mkdir(parents=True, exist_ok=True)
    global_doc = graph.to_dict(layer="knowledge", generated_at=generated_at, generator=GENERATOR)
    (out_dir / "_global.json").write_text(dumps(global_doc), encoding="utf-8")
    write_sqlite(global_doc, out_dir / "_global.sqlite")
    for slug, part in parts.items():
        doc = part.to_dict(layer="merged", generated_at=generated_at, generator=GENERATOR)
        doc["code_graphs"] = merge_reports[slug]["code_graphs"]
        (out_dir / f"{slug}.json").write_text(dumps(doc), encoding="utf-8")
        write_sqlite(doc, out_dir / f"{slug}.sqlite")
    for stale in list(out_dir.glob("*.json")) + list(out_dir.glob("*.sqlite")):
        if stale.stem != "_global" and stale.stem not in parts:
            stale.unlink()
    (out_dir / "_build-report.md").write_text(
        build_report(graph, parts, builder.notes, generated_at, merge_reports), encoding="utf-8")
    return []

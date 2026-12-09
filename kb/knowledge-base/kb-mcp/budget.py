"""Token budget helpers (KB_GRAPH_SPEC.md §5.0): ~4 chars/token, compact evidence strings, caveat collection."""
from __future__ import annotations

import json

HEURISTIC_MATCHES = {"prefix", "hostname", "name", "component-name"}


def estimate_tokens(obj) -> int:
    return len(json.dumps(obj, ensure_ascii=False)) // 4


def evidence_str(evidence: dict | None) -> str | None:
    if not evidence:
        return None
    file = evidence.get("file") or ""
    line = evidence.get("line")
    tag = evidence.get("verification") or ((evidence.get("commit") or "")[:7] or None)
    loc = f"{file}:{line}" if line else file
    return f"{loc} [{tag}]" if tag else loc


def compact_node(node: dict, with_props: bool = False) -> dict:
    ev = node.get("evidence") or {}
    if node.get("layer") == "code" and ev.get("file") and ev["file"] in node["id"]:
        # the file path is already in the id — keep only line + commit
        evidence = (f":{ev['line']} " if ev.get("line") else "") + f"[{(ev.get('commit') or '')[:7]}]"
    else:
        evidence = evidence_str(ev)
    out = {"id": node["id"], "type": node["type"], "evidence": evidence}
    label = str(node.get("label") or "")
    if label and label not in node["id"]:
        out["label"] = label  # omitted when the id already ends with it
    if with_props and node.get("props"):
        out["props"] = node["props"]
    return out


def edge_caveats(edges: list[dict]) -> list[str]:
    """Caveats for unverified/stale knowledge edges and heuristic bridge edges."""
    caveats: list[str] = []
    seen: set[str] = set()
    for edge in edges:
        ev = edge.get("evidence") or {}
        status = ev.get("verification")
        if status in ("unverified", "stale", "partially-verified"):
            msg = f"edge {edge['type']} {edge['src']} → {edge['dst']} dựa trên tài liệu {status} ({ev.get('file')})"
            if msg not in seen:
                caveats.append(msg); seen.add(msg)
        props = edge.get("props") or {}
        if props.get("match") in HEURISTIC_MATCHES or props.get("confidence") == "medium":
            msg = f"edge {edge['type']} {edge['src']} → {edge['dst']} suy ra theo {props.get('match')} (confidence {props.get('confidence', 'medium')}), không phải khai báo trực tiếp"
            if msg not in seen:
                caveats.append(msg); seen.add(msg)
    return caveats

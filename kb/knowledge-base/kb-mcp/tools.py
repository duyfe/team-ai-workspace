"""kb-graph tool implementations — pure functions over GraphStore so they can be unit-tested without a transport.

Tools (KB_GRAPH_SPEC.md §5, KB_GRAPH_UPGRADE_PLAN.md §4): kb_entity, kb_neighbors, kb_impact, kb_trace.
Rules shared by every tool: `project` scopes to one partition (code layer requires it; "*" = knowledge-only
global graph); every node carries a compact evidence string; results over the token budget are truncated with
`truncated: true` + `hint`; heuristic/unverified edges surface in `caveats`; code-layer results carry
`code_graph_stale`. Unknown ids never raise — they return `not_found` + fuzzy `suggestions`.
"""
from __future__ import annotations

import json
import re
import sqlite3
import time
from collections import deque

from budget import compact_node, edge_caveats, estimate_tokens, evidence_str
from graph_store import GraphStore, Partition

DEFAULT_BUDGET = 2000  # measured 2026-09-23: 1500 truncates depth-3 architecture chains (spec §5.0 amendment)
CODE_TYPES = {"CodeDir", "CodeFile", "Symbol", "Route", "EnvVar", "HttpCall", "Package", "ContentType"}
PROTECTED_EDGE_TYPES = {"ROUTES_TO", "WRAPPED_BY", "USES_ENV", "CALLS_HTTP", "CALLS", "ENTRYPOINT", "HAS_CODE", "RESOLVES_TO", "PROVISIONS"}
TRACE_VIA = ["CALLS_HTTP", "CALLS", "ROUTES_TO", "WRAPPED_BY", "IMPORTS", "USES_ENV"]
TERMINAL_FILE_RE = re.compile(r"(service|model|repositor|store|db|client|template)s?[./]", re.I)
PREFERRED_IMPORT_RE = re.compile(r"(service|model|repositor|client|db|store|handler|controller)", re.I)
TYPE_SHORT = {"CodeFile": "file", "CodeDir": "dir", "EnvVar": "envvar", "HttpCall": "http", "EnvInstance": "env",
              "GcpProject": "gcp", "Component": "component", "Project": "project", "Secret": "secret", "Route": "route",
              "Symbol": "sym", "Integration": "integration", "ADR": "adr", "Package": "pkg"}


def project_of(node_id: str) -> str | None:
    if node_id.startswith(("runtime:", "gcp:", "intg:", "dev:", "doc:", "pkg:", "mw:", "host:", "tfres:", "envname:")):
        return None
    kind, _, rest = node_id.partition(":")
    if kind == "proj":
        return rest
    if kind == "adr":
        parts = rest.split("/")
        return parts[1] if len(parts) > 2 else None
    if kind == "ctype":
        return rest.split(":", 1)[0]
    return rest.split("/", 1)[0] if "/" in rest else None


class Tools:
    def __init__(self, store: GraphStore, budget: int = DEFAULT_BUDGET):
        self.store = store
        self.budget = budget

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _code_id(node_id: str) -> bool:
        return node_id.split(":", 1)[0] in ("code", "sym", "route", "envvar", "http", "ctype")

    def _part(self, project: str | None, node_id: str | None = None) -> tuple[Partition | None, dict | None]:
        if node_id and self._code_id(node_id) and project in (None, "", "*"):
            owner = project_of(node_id)
            return None, {"error": "code layer requires project=<slug>; project='*' serves the knowledge layer only",
                          "hint": f"retry with project='{owner}'" if owner else "pass the project slug"}
        part = self.store.get(project or "*")
        if part is None:
            # A missing partition means either an unknown slug or an unbuilt index; without the
            # kb_index_stale flag the caller reads both as "the KB does not cover this project"
            # and falls back to scanning source repos (AGENTS.md §1.4).
            err = {"not_found": True, "error": f"project '{project}' has no graph partition",
                   "suggestions": self.store.projects()}
            stale = self.store.kb_index_stale()
            if stale:
                err.update(stale)
                err["error"] = (f"index chưa build (hoặc đã cũ) — không kết luận được project '{project}' "
                                f"có trong KB hay không; chạy scripts/kb_refresh.py rồi hỏi lại")
                err.setdefault("caveats", []).insert(0, "KHÔNG scan repo nguồn dựa trên kết quả này")
            return None, err
        return part, None

    @staticmethod
    def _layer_ok(node: dict, layer: str) -> bool:
        return layer in (None, "any") or node.get("layer") == layer

    def _find(self, part: Partition, query: str, layer: str = "any", limit: int = 5) -> list[str]:
        if query in part.nodes and self._layer_ok(part.nodes[query], layer):
            return [query]
        q = query.strip().lower()
        exact = [i for i in part.label_index.get(q, []) if self._layer_ok(part.nodes[i], layer)]
        if exact:
            return sorted(exact, key=lambda i: (part.nodes[i]["layer"] != "knowledge", len(i)))[:limit]
        hits = [i for i, n in part.nodes.items()
                if self._layer_ok(n, layer) and (q in str(n.get("label", "")).lower() or q in i.lower())]
        hits.sort(key=lambda i: (part.nodes[i]["layer"] != "knowledge", str(part.nodes[i].get("label", "")).lower().find(q) != 0, len(i)))
        return hits[:limit]

    def _found_elsewhere(self, query: str, exclude: str | None) -> list[str]:
        glob = self.store.global_graph()
        if glob is None:
            return []
        q = query.strip().lower()
        projects = {project_of(i) for i, n in glob.nodes.items() if q in str(n.get("label", "")).lower() or q in i.lower()}
        return sorted(p for p in projects if p and p != exclude)

    @staticmethod
    def _edges(part: Partition, node_id: str, direction: str) -> list[dict]:
        out: list[dict] = []
        if direction in ("out", "both") and node_id in part.graph:
            for src, dst, key, data in part.graph.out_edges(node_id, keys=True, data=True):
                out.append({"src": src, "dst": dst, "type": key, "props": data.get("props") or {}, "evidence": data.get("evidence")})
        if direction in ("in", "both") and node_id in part.graph:
            for src, dst, key, data in part.graph.in_edges(node_id, keys=True, data=True):
                out.append({"src": src, "dst": dst, "type": key, "props": data.get("props") or {}, "evidence": data.get("evidence")})
        return out

    def _stale(self, part: Partition, node_ids) -> bool | str | dict | None:
        comps = set()
        for i in node_ids:
            kind, _, rest = i.partition(":")
            if kind in ("code", "sym", "route", "envvar", "http") and "/" in rest:
                comps.add(rest.split("/", 1)[1].split(":", 1)[0])
            elif kind == "comp" and "/" in rest and rest.split("/", 1)[1] in part.code_graphs:
                comps.add(rest.split("/", 1)[1])
        comps = sorted(comps)
        if not comps:
            return None
        info = self.store.stale_info(part)
        values = {c: info.get(c, {}).get("code_graph_stale", "unknown") for c in comps}
        return values[comps[0]] if len(comps) == 1 else values

    def _not_found(self, part: Partition, query: str, project: str | None) -> dict:
        result = {"not_found": True, "query": query, "suggestions": self._find(part, query, "any", 5)}
        elsewhere = self._found_elsewhere(query, part.slug if part.slug != "_global" else None)
        if elsewhere:
            result["found_in_other_project"] = elsewhere
        return result

    EDGE_PROPS_KEEP = ("match", "confidence", "handler", "middleware", "envs", "env", "source", "matcher", "location", "env_var")

    @classmethod
    def _summary_edge(cls, edge: dict) -> list:
        """Compact edge: [src, TYPE, dst] or [src, TYPE, dst, props]."""
        props = {k: v for k, v in (edge["props"] or {}).items() if k in cls.EDGE_PROPS_KEEP}
        return [edge["src"], edge["type"], edge["dst"]] + ([props] if props else [])

    @staticmethod
    def _rank(node_type: str, layer: str | None, protected: bool = False) -> int:
        """Cut order under budget pressure: higher rank goes first. Chain endpoints (ROUTES_TO/WRAPPED_BY/...) rank with Route."""
        if layer == "knowledge":
            return 0
        if node_type == "Route" or (protected and node_type in ("Symbol", "CodeFile", "CodeDir")):
            return 1
        return {"HttpCall": 2, "ContentType": 2, "EnvVar": 3, "Symbol": 3, "CodeDir": 4, "CodeFile": 5, "Collapsed": 6, "Package": 7}.get(node_type, 5)

    # ------------------------------------------------------------------ kb_entity
    def kb_entity(self, query: str, project: str = "*", layer: str = "any", limit: int = 5) -> dict:
        part, err = self._part(project, query)
        if err:
            return err
        ids = self._find(part, query, layer, limit)
        if not ids:
            return self._not_found(part, query, project)
        matches = []
        for node_id in ids:
            node = part.nodes[node_id]
            summary: dict[tuple[str, str], dict] = {}
            for edge in self._edges(part, node_id, "both"):
                direction = "out" if edge["src"] == node_id else "in"
                other = edge["dst"] if direction == "out" else edge["src"]
                entry = summary.setdefault((edge["type"], direction), {"type": edge["type"], "dir": direction, "count": 0, "sample": []})
                entry["count"] += 1
                if len(entry["sample"]) < 3:
                    entry["sample"].append(other)
            matches.append({"node": compact_node(node, with_props=True),
                            "edge_summary": sorted(summary.values(), key=lambda e: (e["dir"], -e["count"], e["type"]))})
        result = {"project": part.slug, "matches": matches, "truncated": False}
        stale = self._stale(part, ids)
        if stale is not None:
            result["code_graph_stale"] = stale
        elsewhere = self._found_elsewhere(query, part.slug if part.slug != "_global" else None)
        if elsewhere and part.slug != "_global":
            result["found_in_other_project"] = elsewhere
        while estimate_tokens(result) > self.budget and len(result["matches"]) > 1:
            result["matches"].pop()
            result["truncated"] = True
            result["hint"] = "narrow the query or set limit=1"
        if estimate_tokens(result) > self.budget and result["matches"]:
            result["matches"][0]["node"].pop("props", None)
            result["truncated"] = True
            result["hint"] = "props dropped; use kb_neighbors for the full relation list"
        return self._with_freshness(result)

    # ------------------------------------------------------------------ kb_neighbors
    def kb_neighbors(self, id: str, project: str = "*", edge_types: list[str] | None = None, direction: str = "both",
                     depth: int = 1, layer: str = "any", limit_nodes: int = 60) -> dict:
        part, err = self._part(project, id)
        if err:
            return err
        root = id if id in part.nodes else (self._find(part, id, "any", 1) or [None])[0]
        if root is None:
            return self._not_found(part, id, project)
        if part.slug == "_global" and (part.nodes[root]["layer"] == "code" or layer == "code"):
            return {"error": "code layer requires project=<slug>; project='*' serves the knowledge layer only", "root": root}
        depth = max(1, min(int(depth), 3))
        allowed = set(edge_types) if edge_types else None
        nodes: dict[str, int] = {root: 0}
        edges: list[dict] = []
        seen_edges: set[tuple] = set()
        queue = deque([root])
        while queue:
            current = queue.popleft()
            if nodes[current] >= depth:
                continue
            for edge in self._edges(part, current, direction):
                if allowed and edge["type"] not in allowed:
                    continue
                other = edge["dst"] if edge["src"] == current else edge["src"]
                if other not in part.nodes or not self._layer_ok(part.nodes[other], layer):
                    continue
                # From a directory or file, do not climb CONTAINS to the parent in 'both' mode — that would fan out
                # into sibling directories. Symbols/Routes may still reach their containing file.
                if edge["type"] == "CONTAINS" and edge["dst"] == current and direction == "both" \
                        and part.nodes[current]["type"] in ("CodeDir", "CodeFile"):
                    continue
                key = (edge["src"], edge["type"], edge["dst"])
                if key not in seen_edges:
                    seen_edges.add(key)
                    edges.append(edge)
                # Directory nesting is structure, not a semantic hop: CONTAINS from a CodeDir costs 0 depth.
                cost = 0 if edge["type"] == "CONTAINS" and part.nodes[edge["src"]]["type"] == "CodeDir" else 1
                if other not in nodes or nodes[current] + cost < nodes[other]:
                    nodes[other] = nodes[current] + cost
                    queue.append(other)
        result_nodes, result_edges, note = self._collapse(part, root, nodes, edges, limit_nodes)
        result = {"project": part.slug, "root": root,
                  "nodes": [compact_node(part.nodes[i]) if i in part.nodes else i_node for i, i_node in result_nodes],
                  "edges": [self._summary_edge(e) for e in result_edges], "truncated": bool(note)}
        if note:
            result["truncation_note"] = note
            result["hint"] = "narrow with edge_types, a smaller depth, layer=knowledge, or start from a sub-directory id"
        caveats = edge_caveats(edges)
        if caveats:
            result["caveats"] = caveats[:8]
        stale = self._stale(part, [i for i, _ in result_nodes])
        if stale is not None:
            result["code_graph_stale"] = stale
        # budget step 1: aggregate parallel edges (16 routes → same middleware becomes one edge with a count)
        if estimate_tokens(result) > self.budget:
            result["edges"] = self._aggregate_edges(result["edges"], {n["id"]: n["type"] for n in result["nodes"]})
            result["truncated"] = True
            result["truncation_note"] = "parallel edges aggregated as '<type>:*(N)' endpoints"
        # budget step 2: collapse harder (keeps routes / env vars / edge-bearing symbols), step 3: cut least important nodes
        limit = limit_nodes
        while estimate_tokens(result) > self.budget and limit > 12:
            limit = max(12, limit * 2 // 3)
            result_nodes, result_edges, note = self._collapse(part, root, nodes, edges, limit)
            result["nodes"] = [compact_node(part.nodes[i]) if i in part.nodes else i_node for i, i_node in result_nodes]
            result["edges"] = self._aggregate_edges([self._summary_edge(e) for e in result_edges], {n["id"]: n["type"] for n in result["nodes"]})
            result["truncated"] = True
            result["truncation_note"] = (note or "") + " | tightened for token budget"
            result["hint"] = "narrow with edge_types / depth / layer, or start from a sub-directory id"
        protected_ids = {root}
        for e in edges:
            if e["type"] == "USES_ENV":
                protected_ids.add(e["dst"])
            elif e["type"] in PROTECTED_EDGE_TYPES:
                protected_ids.update((e["src"], e["dst"]))
        while estimate_tokens(result) > self.budget and len(result["nodes"]) > 8:
            drop = max(1, len(result["nodes"]) // 5)
            degree: dict[str, int] = {}
            for e in result["edges"]:
                degree[e[0]] = degree.get(e[0], 0) + 1
                degree[e[2]] = degree.get(e[2], 0) + 1
            ordered = sorted(result["nodes"], key=lambda n: (-self._rank(n["type"], "knowledge" if n["id"] in part.nodes and part.nodes[n["id"]]["layer"] == "knowledge" else "code", n["id"] in protected_ids), degree.get(n["id"], 0), -nodes.get(n["id"], 0), n["id"] != root))
            victims = {n["id"] for n in ordered[:drop] if n["id"] != root}
            result["nodes"] = [n for n in result["nodes"] if n["id"] not in victims]
            keep_ids = {n["id"] for n in result["nodes"]}
            result["edges"] = [e for e in result["edges"] if e[0] in keep_ids and e[2] in keep_ids]
            result["truncated"] = True
            result["truncation_note"] = (result.get("truncation_note") or "") + f" | {len(victims)} least-important nodes dropped"
        return self._with_freshness(result)

    @staticmethod
    def _aggregate_edges(edges: list[list], node_types: dict[str, str], threshold: int = 4) -> list[list]:
        """Group ≥threshold edges that share (TYPE, dst) or (src, TYPE) and whose other endpoints share a node type
        into one edge whose endpoint reads '<type>:*(N)'. Props of grouped edges are dropped (they differ per edge)."""
        by_dst: dict[tuple, list[list]] = {}
        for e in edges:
            by_dst.setdefault((e[1], e[2], node_types.get(e[0], "?")), []).append(e)
        out: list[list] = []
        used: set[int] = set()
        for (etype, dst, stype), group in by_dst.items():
            if len(group) >= threshold:
                out.append([f"{stype.lower()}:*({len(group)})", etype, dst, {"count": len(group)}])
                used.update(id(e) for e in group)
        by_src: dict[tuple, list[list]] = {}
        for e in edges:
            if id(e) not in used:
                by_src.setdefault((e[0], e[1], node_types.get(e[2], "?")), []).append(e)
        for (src, etype, dtype), group in by_src.items():
            if len(group) >= threshold:
                out.append([src, etype, f"{dtype.lower()}:*({len(group)})", {"count": len(group)}])
                used.update(id(e) for e in group)
        out += [e for e in edges if id(e) not in used]
        return out

    def _collapse(self, part: Partition, root: str, nodes: dict[str, int], edges: list[dict], limit: int):
        ordered = sorted(nodes, key=lambda i: (nodes[i], i))
        if len(ordered) <= limit:
            return [(i, None) for i in ordered], edges, None
        protected = {root}
        for edge in edges:
            if edge["type"] == "USES_ENV":
                protected.add(edge["dst"])  # the env var, not every file that reads it
            elif edge["type"] in PROTECTED_EDGE_TYPES:
                protected.update((edge["src"], edge["dst"]))
        groups: dict[str, list[str]] = {}
        mapping: dict[str, str] = {}
        for node_id in ordered:
            node = part.nodes[node_id]
            if node_id in protected or node["layer"] != "code" or node["type"] in ("Route", "EnvVar", "HttpCall"):
                continue
            if node["type"] == "Package":
                mapping[node_id] = "pkg:*"
                groups.setdefault("pkg:*", []).append(node_id)
            elif node["type"] in ("CodeFile", "Symbol", "CodeDir"):
                scope, _, rel = node_id.partition(":")[2].partition(":")
                path = rel.split("#")[0]
                directory = path.rsplit("/", 1)[0] if "/" in path else "."
                group_id = f"code:{scope}:{directory}/*"
                mapping[node_id] = group_id
                groups.setdefault(group_id, []).append(node_id)
        kept = [i for i in ordered if i not in mapping]
        synthetic = []
        for group_id, members in sorted(groups.items()):
            files = sum(1 for m in members if part.nodes[m]["type"] == "CodeFile")
            label = f"{group_id.split(':', 2)[2]} ({files} files, {len(members) - files} symbols)" if group_id != "pkg:*" else f"* ({len(members)} packages)"
            synthetic.append((group_id, {"id": group_id, "type": "Collapsed", "label": label, "evidence": None, "members": len(members)}))
        new_edges: list[dict] = []
        seen: set[tuple] = set()
        for edge in edges:
            src, dst = mapping.get(edge["src"], edge["src"]), mapping.get(edge["dst"], edge["dst"])
            if src == dst:
                continue
            key = (src, edge["type"], dst)
            if key in seen:
                continue
            seen.add(key)
            new_edges.append({**edge, "src": src, "dst": dst, "props": {} if src in groups or dst in groups else edge["props"]})
        note = f"{len(mapping)} code nodes collapsed into {len(groups)} directory/package summaries (limit_nodes={limit})"
        result_nodes = [(i, None) for i in kept] + synthetic
        if len(result_nodes) > limit:
            degree: dict[str, int] = {}
            for e in new_edges:
                degree[e["src"]] = degree.get(e["src"], 0) + 1
                degree[e["dst"]] = degree.get(e["dst"], 0) + 1

            def keep_key(item):
                node_id, synth = item
                if node_id == root:
                    return (-1, 0, 0, node_id)
                ntype = synth["type"] if synth else part.nodes[node_id]["type"]
                layer = None if synth else part.nodes[node_id]["layer"]
                # rank, then hubs first (a middleware wrapping 16 routes beats a single handler), then nearest
                return (self._rank(ntype, layer, node_id in protected), -degree.get(node_id, 0), nodes.get(node_id, 0), node_id)
            result_nodes = sorted(result_nodes, key=keep_key)[:limit]
            result_nodes.sort(key=lambda item: (nodes.get(item[0], 99), item[0]))
            keep_ids = {i for i, _ in result_nodes}
            new_edges = [e for e in new_edges if e["src"] in keep_ids and e["dst"] in keep_ids]
            note += f"; further cut to {limit} nodes (least important first)"
        return result_nodes, new_edges, note

    # ------------------------------------------------------------------ kb_impact
    def kb_impact(self, id: str, project: str = "*", direction: str = "in", max_depth: int = 4,
                  stop_types: list[str] | None = None, group_by: str = "project") -> dict:
        part, err = self._part(project, id)
        if err:
            return err
        target = id if id in part.nodes else (self._find(part, id, "any", 1) or [None])[0]
        if target is None:
            return self._not_found(part, id, project)
        stops = set(stop_types or ["Project"])
        parents: dict[str, tuple[str, dict] | None] = {target: None}
        depth_of = {target: 0}
        queue = deque([target])
        used_edges: list[dict] = []
        while queue:
            current = queue.popleft()
            if depth_of[current] >= max_depth or (current != target and part.nodes[current]["type"] in stops):
                continue
            for edge in self._edges(part, current, direction):
                other = edge["src"] if direction == "in" else edge["dst"]
                if other in parents or other not in part.nodes:
                    continue
                parents[other] = (current, edge)
                depth_of[other] = depth_of[current] + 1
                used_edges.append(edge)
                queue.append(other)
        items = []
        for node_id in sorted((i for i in parents if i != target), key=lambda i: (depth_of[i], i)):
            steps = []
            cursor = node_id
            while parents[cursor] is not None:
                prev, edge = parents[cursor]
                steps.append(f"{TYPE_SHORT.get(part.nodes[cursor]['type'], part.nodes[cursor]['type'].lower())} → {edge['type']}")
                cursor = prev
            path = " → ".join(steps + [TYPE_SHORT.get(part.nodes[target]["type"], part.nodes[target]["type"].lower())])
            items.append({"id": node_id, "type": part.nodes[node_id]["type"], "depth": depth_of[node_id], "path": path,
                          "evidence": evidence_str(part.nodes[node_id].get("evidence"))})
        groups: dict[str, list[dict]] = {}
        for item in items:
            key = (project_of(item["id"]) or "shared") if group_by == "project" else item["type"]
            groups.setdefault(key, []).append(item)
        result = {"project": part.slug, "target": target, "direction": direction, "impacted_total": len(items),
                  "impacted": [{"group": g, "items": v} for g, v in sorted(groups.items())], "truncated": False}
        caveats = edge_caveats(used_edges)
        if caveats:
            result["caveats"] = caveats[:8]
        stale = self._stale(part, parents)
        if stale is not None:
            result["code_graph_stale"] = stale
        # budget: keep nearest items per group, count the rest
        current_max = max_depth
        while estimate_tokens(result) > self.budget and current_max > 1:
            current_max -= 1
            for group in result["impacted"]:
                kept = [i for i in group["items"] if i["depth"] <= current_max]
                cut = len(group["items"]) - len(kept)
                if cut:
                    group["items"] = kept
                    group["truncated_items"] = group.get("truncated_items", 0) + cut
            result["truncated"] = True
            result["hint"] = f"only depth ≤ {current_max} shown; lower max_depth or add stop_types"
        return self._with_freshness(result)

    # ------------------------------------------------------------------ freshness (2026-09-23)
    def _with_freshness(self, result: dict) -> dict:
        stale = self.store.kb_index_stale()
        if stale:
            result.update(stale)
            result.setdefault("caveats", []).insert(0, f"KB docs mới hơn graph ({stale.get('newest_kb_file', '?')}) — dữ liệu knowledge layer có thể cũ, chạy scripts/kb_refresh.py")
        return result

    def kb_status(self) -> dict:
        """Freshness overview: KB docs vs graph build, and per-component code graph vs local repo HEAD."""
        out: dict = {"graph_dir": str(self.store.graph_dir), "projects": self.store.projects(), "kb_index_stale": False}
        stale = self.store.kb_index_stale()
        if stale:
            out.update(stale)
        glob = self.store.global_graph()
        if glob:
            out["global_generated_at"] = glob.doc.get("generated_at")
            out["global_nodes"] = len(glob.nodes)
        components = []
        for slug in self.store.projects():
            part = self.store.get(slug)
            if part is None:
                continue
            for comp, info in sorted(self.store.stale_info(part).items()):
                components.append({"project": slug, "component": comp, **info})
        out["code_graphs"] = components
        out["stale_components"] = [f"{c['project']}/{c['component']}" for c in components if c["code_graph_stale"] is True]
        out["unknown_components"] = [f"{c['project']}/{c['component']}" for c in components if c["code_graph_stale"] == "unknown"]
        out["hint"] = "scripts/kb_refresh.py rebuilds stale code graphs and the index in one command"
        return out

    SQL_FORBIDDEN = re.compile(r"\b(attach|detach|pragma|insert|update|delete|drop|alter|create|replace|vacuum|reindex)\b", re.I)

    def kb_sql(self, project: str, sql: str, limit: int = 200) -> dict:
        """Read-only SQL over one partition's SQLite mirror (project='*' → global knowledge + catalog).
        Tables nodes/edges + views v_component, v_route, v_symbol, v_envvar, v_httpcall, v_secret, v_package."""
        path = self.store.sqlite_path(project)
        if path is None:
            return {"error": f"no SQLite mirror for project '{project}' — run scripts/kb_refresh.py", "projects": self.store.projects()}
        statement = sql.strip().rstrip(";")
        if not re.match(r"^(select|with)\b", statement, re.I) or ";" in statement or self.SQL_FORBIDDEN.search(statement):
            return {"error": "only a single SELECT / WITH statement is allowed (read-only)", "sql": statement[:200]}
        limit = max(1, min(int(limit), 500))
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        deadline = time.time() + 5.0
        conn.set_progress_handler(lambda: 1 if time.time() > deadline else 0, 10000)
        try:
            cursor = conn.execute(statement)
            columns = [d[0] for d in cursor.description] if cursor.description else []
            rows = cursor.fetchmany(limit + 1)
        except sqlite3.Error as exc:
            conn.close()
            return {"error": f"sqlite: {exc}", "sql": statement[:300], "hint": "tables: nodes(id,type,label,layer,props,ev_file,ev_line,ev_verification,ev_commit), edges(src,type,dst,props,...); views v_component, v_route, v_symbol, v_envvar, v_httpcall, v_secret, v_package; props are JSON → json_extract(props,'$.key')"}
        conn.close()
        truncated = len(rows) > limit
        rows = [list(r) for r in rows[:limit]]
        result = {"project": "_global" if project in ("*", "", None) else project, "columns": columns, "rows": rows, "row_count": len(rows), "truncated": truncated}
        while estimate_tokens(result) > self.budget and len(result["rows"]) > 5:
            result["rows"] = result["rows"][: len(result["rows"]) * 2 // 3]
            result["row_count"] = len(result["rows"])
            result["truncated"] = True
            result["hint"] = "token budget: add WHERE / LIMIT or select fewer columns"
        return self._with_freshness(result)

    # ------------------------------------------------------------------ kb_find / kb_compare (v2-B)
    @staticmethod
    def _regex(pattern: str | None):
        if not pattern:
            return None
        try:
            return re.compile(pattern, re.I)
        except re.error:
            return re.compile(re.escape(pattern), re.I)

    def _used_by(self, part: Partition, node_id: str, limit: int = 40) -> list[dict]:
        """For a shared/category node: components (grouped info) pointing at it, with edge props."""
        rows = []
        for edge in self._edges(part, node_id, "in"):
            src = edge["src"]
            rows.append({"project": project_of(src) or "shared", "component": src.split("/", 1)[1] if src.startswith("comp:") else src,
                         "edge": edge["type"], **({"props": edge["props"]} if edge["props"] else {})})
        rows.sort(key=lambda r: (r["project"], r["component"], r["edge"]))
        return rows[:limit]

    def kb_find(self, query: str | None = None, type: str | None = None, project: str = "*", props: dict | None = None,
                layer: str = "any", limit: int = 30) -> dict:
        """Generic node filter: regex on label/id (`query`), node `type`, per-key regex on props; project '*' searches the
        global graph (knowledge + catalog), a slug searches that partition (incl. code layer)."""
        part, err = self._part(project)
        if err:
            return err
        rx = self._regex(query)
        prop_rx = {k: self._regex(str(v)) for k, v in (props or {}).items()}
        hits = []
        for node_id, node in part.nodes.items():
            if type and node["type"].lower() != type.lower():
                continue
            if not self._layer_ok(node, layer):
                continue
            if rx and not (rx.search(node_id) or rx.search(str(node.get("label", "")))):
                continue
            ok = True
            for key, prx in prop_rx.items():
                value = (node.get("props") or {}).get(key)
                if value is None or (prx and not prx.search(json.dumps(value, ensure_ascii=False))):
                    ok = False
                    break
            if ok:
                hits.append(node_id)
        hits.sort(key=lambda i: (part.nodes[i]["type"], i))
        total = len(hits)
        hits = hits[:limit]
        matches = []
        for node_id in hits:
            node = part.nodes[node_id]
            entry = compact_node(node, with_props=True)
            if project_of(node_id) is None:  # category node → who uses it, grouped by project
                used = self._used_by(part, node_id)
                entry["used_by"] = used
                entry["projects"] = sorted({u["project"] for u in used})
            else:
                entry["project"] = project_of(node_id)
            matches.append(entry)
        result = {"project": part.slug, "query": query, "type": type, "total": total, "matches": matches, "truncated": total > len(matches)}
        if total > len(matches):
            result["hint"] = "narrow with type / props or raise limit"
        while estimate_tokens(result) > self.budget and len(result["matches"]) > 1:
            result["matches"].pop()
            result["truncated"] = True
            result["hint"] = "token budget: fewer matches returned — narrow with type/props or use kb_compare"
        return self._with_freshness(result)

    def kb_compare(self, type: str, query: str | None = None, project: str = "*", prop_keys: list[str] | None = None, limit: int = 60) -> dict:
        """Flat comparison table across projects: one row per (project, component, category node) with edge props —
        e.g. type='Middleware', query='rate' → who applies rate limiting and on how many routes."""
        part, err = self._part(project)
        if err:
            return err
        rx = self._regex(query)
        rows = []
        for node_id, node in part.nodes.items():
            if node["type"].lower() != type.lower() or project_of(node_id) is not None:
                continue
            if rx and not (rx.search(node_id) or rx.search(str(node.get("label", "")))):
                continue
            for edge in self._edges(part, node_id, "in"):
                src = edge["src"]
                row = {"project": project_of(src) or "shared", "component": src.split("/", 1)[1] if src.startswith("comp:") else src,
                       type.lower(): node.get("label"), "edge": edge["type"]}
                for key, value in (edge["props"] or {}).items():
                    if not prop_keys or key in prop_keys:
                        row[key] = value
                rows.append(row)
        rows.sort(key=lambda r: (r["project"], r["component"], r[type.lower()]))
        total = len(rows)
        result = {"project": part.slug, "type": type, "query": query, "total": total, "rows": rows[:limit],
                  "projects": sorted({r["project"] for r in rows}), "truncated": total > limit}
        while estimate_tokens(result) > self.budget and len(result["rows"]) > 5:
            result["rows"] = result["rows"][: len(result["rows"]) * 2 // 3]
            result["truncated"] = True
            result["hint"] = "token budget: narrow with query or prop_keys"
        return self._with_freshness(result)

    # ------------------------------------------------------------------ kb_trace
    def kb_trace(self, project: str, from_node: str, to_node: str | None = None, via: list[str] | None = None,
                 max_depth: int = 8, max_paths: int = 3) -> dict:
        from_, to = from_node, to_node
        if project in (None, "", "*"):
            return {"error": "kb_trace needs project=<slug> (it walks the code layer)"}
        part, err = self._part(project)
        if err:
            return err
        starts = [from_] if from_ in part.nodes else self._find(part, from_, "any", 3)
        if not starts:
            return self._not_found(part, from_, project)
        start = sorted(starts, key=lambda i: (part.nodes[i]["type"] not in ("Symbol", "Route", "HttpCall", "Component"), i))[0]
        target = None
        if to:
            found = [to] if to in part.nodes else self._find(part, to, "any", 1)
            if not found:
                return self._not_found(part, to, project)
            target = found[0]
        via = via or TRACE_VIA
        order = {t: i for i, t in enumerate(via)}
        paths: list[list[tuple[str, dict | None]]] = []
        expansions = 0

        def next_hops(node_id: str) -> list[tuple[str, dict]]:
            hops: list[tuple[str, dict]] = []
            for edge in self._edges(part, node_id, "out"):
                if edge["type"] in order and edge["dst"] in part.nodes:
                    if edge["type"] == "IMPORTS" and edge["dst"].startswith("pkg:"):
                        continue
                    hops.append((edge["dst"], edge))
            if part.nodes[node_id]["type"] == "Symbol":  # step to the containing file to follow its imports
                for edge in self._edges(part, node_id, "in"):
                    if edge["type"] == "CONTAINS" and edge["src"].startswith("code:"):
                        hops.append((edge["src"], {**edge, "type": "IN_FILE"}))
            hops.sort(key=lambda h: (order.get(h[1]["type"], len(order)), 0 if PREFERRED_IMPORT_RE.search(h[0]) else 1, h[0]))
            imports = [h for h in hops if h[1]["type"] == "IMPORTS"]
            others = [h for h in hops if h[1]["type"] != "IMPORTS"]
            return others + imports[:6]

        def dfs(node_id: str, path: list[tuple[str, dict | None]], visited: set[str]) -> None:
            nonlocal expansions
            if expansions > 4000 or len(paths) >= max_paths * 8:
                return
            expansions += 1
            if target and node_id == target:
                paths.append(path + [(node_id, None)])
                return
            if len(path) >= max_depth:
                paths.append(path + [(node_id, None)])
                return
            hops = [h for h in next_hops(node_id) if h[0] not in visited]
            node = part.nodes[node_id]
            if not target and node["type"] == "CodeFile" and TERMINAL_FILE_RE.search(node_id) and path and path[-1][1] and path[-1][1]["type"] in ("IMPORTS", "ROUTES_TO"):
                paths.append(path + [(node_id, None)])
                return
            if not hops:
                if not target:
                    paths.append(path + [(node_id, None)])
                return
            for dst, edge in hops:
                dfs(dst, path + [(node_id, edge)], visited | {dst})

        dfs(start, [], {start})
        if target:
            paths = [p for p in paths if p[-1][0] == target]

        def score(p):
            types = [e["type"] for _, e in p if e]
            return (0 if "CALLS" in types else 1, 0 if "ROUTES_TO" in types else 1, -len(p))

        paths.sort(key=score)
        chosen = paths[:max_paths]
        out_paths = []
        used_edges: list[dict] = []
        for p in chosen:
            hops = []
            for node_id, edge in p:
                hop = {"node": compact_node(part.nodes[node_id])}
                if edge:
                    hop["edge"] = edge["type"]
                    if edge["props"]:
                        hop["edge_props"] = edge["props"]
                    used_edges.append(edge)
                hops.append(hop)
            out_paths.append({"hops": hops})
        result = {"project": part.slug, "from": start, "to": target, "paths": out_paths, "paths_found": len(paths),
                  "caveats": ["trace tĩnh — middleware/DI runtime, dynamic dispatch không hiện ở đây"] + edge_caveats(used_edges)[:6],
                  "truncated": len(paths) > len(chosen)}
        stale = self._stale(part, [n for p in chosen for n, _ in p])
        if stale is not None:
            result["code_graph_stale"] = stale
        while estimate_tokens(result) > self.budget and len(result["paths"]) > 1:
            result["paths"].pop()
            result["truncated"] = True
            result["hint"] = "fewer paths returned for token budget; pass `to` to pin the destination"
        return self._with_freshness(result)

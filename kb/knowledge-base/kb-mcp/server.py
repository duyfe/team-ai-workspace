#!/usr/bin/env python3
"""kb-graph — MCP server over the KB graph partitions (KB_GRAPH_SPEC.md §5, KB_GRAPH_UPGRADE_PLAN.md §4).

Plain stdio MCP, usable from Claude Code, Gemini CLI, Copilot CLI/VS Code, Codex. Config resolution:
  --config <path>  →  $KB_MCP_CONFIG  →  kb-mcp.config.yaml next to this file  →  defaults (../index/graph).
Logs go to stderr only; stdout is the protocol channel.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import yaml
from mcp.server import MCPServer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))

from graph_store import GraphStore  # noqa: E402
from tools import DEFAULT_BUDGET, Tools  # noqa: E402


def load_config(explicit: str | None) -> dict:
    candidates = [explicit, os.environ.get("KB_MCP_CONFIG"), str(HERE / "kb-mcp.config.yaml")]
    for candidate in candidates:
        if candidate and Path(candidate).expanduser().is_file():
            data = yaml.safe_load(Path(candidate).expanduser().read_text(encoding="utf-8")) or {}
            data["_source"] = str(Path(candidate).expanduser())
            return data
    return {"_source": "defaults"}


def autobuild_index(kb_root: Path, store: GraphStore) -> None:
    """Rebuild index/ when it is missing or older than the KB docs.

    index/ is generated and deliberately not tracked in git (shared/decisions/2026-09-24-untrack-generated-index-artifacts.md),
    so a fresh clone or a `git pull` that brings new docs leaves it absent or stale. Rebuilding here (~2s) keeps
    that invisible to the developer. A failure is reported on stderr and never blocks startup: serving a stale
    graph that still flags kb_index_stale beats serving nothing.
    """
    reason = store.kb_index_stale()
    if not reason:
        return
    script = kb_root / "scripts" / "build_index.py"
    if not script.is_file():
        print(f"kb-graph: index stale ({reason.get('reason') or reason.get('newest_kb_file')}) "
              f"and {script} not found — run scripts/kb_refresh.py", file=sys.stderr)
        return
    print(f"kb-graph: rebuilding index — {reason.get('reason') or 'KB docs newer than graph: ' + str(reason.get('newest_kb_file'))}",
          file=sys.stderr)
    r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    tail = (r.stdout.strip().splitlines() or [""])[-1] if r.stdout.strip() else r.stderr.strip()[-300:]
    print(f"kb-graph: {'index rebuilt' if r.returncode == 0 else 'index rebuild FAILED'} — {tail}", file=sys.stderr)
    # no cache invalidation needed: GraphStore.get() reloads a partition whenever its mtime changes


def build_tools(config: dict) -> Tools:
    kb_root = Path(config.get("kb_root") or HERE.parent).expanduser()
    graph_dir = kb_root / (config.get("graph_dir") or "index/graph")
    store = GraphStore(graph_dir, config.get("repos") or {}, kb_root=kb_root)
    if config.get("autobuild_index", True):
        autobuild_index(kb_root, store)
    return Tools(store, int(config.get("token_budget") or DEFAULT_BUDGET))  # default 2000 (see tools.py)


INSTRUCTIONS = """Knowledge graph of the project KB: knowledge layer (projects, components, environments, GCP projects,
integrations, secrets, ADRs) + code layer (files, symbols, routes, env vars, HTTP calls) with bridge edges.
Always pass project=<slug> (map the repo's `git remote get-url origin` to repo_url in the KB index); project="*"
serves the global graph: knowledge layer + catalog layer (packages/versions, middleware, hosts, terraform resource types,
env var names per component) for cross-project questions — never code internals of a project. Absence of an edge is NOT absence of a
relation — static analysis misses runtime wiring; say "theo graph tĩnh" when concluding negatively. Surface
`caveats`, `code_graph_stale`, `kb_index_stale` and `confidence: medium` to the user. When something is stale, the fix is
one command: `python3 knowledge-base/scripts/kb_refresh.py`. kb_sql lets you compose questions the 6 canned tools do not cover.
Never edit graph JSON by hand."""


def create_server(config: dict) -> MCPServer:
    tools = build_tools(config)
    mcp = MCPServer("kb-graph", instructions=INSTRUCTIONS)

    def dump(result: dict) -> str:
        # compact JSON: indent=1 inflated the payload ~40% versus the budget estimate (measured 2026-09-24)
        return json.dumps(result, ensure_ascii=False, separators=(",", ":"))

    @mcp.tool(name="kb_entity", description=(
        "START HERE for any question about a project's components, routes, env vars, secrets, symbols or 'which projects use X' "
        "(VI: 'dự án nào dùng', 'component nào', 'env var nào', 'secret nào'). "
        "Resolve an id or fuzzy name to graph nodes with a grouped relation summary (type, direction, count, up to 3 samples). "
        "Use first when you only know a name (component, route path, env var, secret, symbol). "
        "project: KB project slug (required for code-layer nodes; '*' = knowledge layer of all projects). "
        "layer: any|knowledge|code. Returns not_found + suggestions (+ found_in_other_project) when nothing matches."))
    def kb_entity(query: str, project: str = "*", layer: str = "any", limit: int = 5) -> str:
        return dump(tools.kb_entity(query, project, layer, limit))

    @mcp.tool(name="kb_neighbors", description=(
        "USE FIRST (before reading any repo file) for architecture / structure questions: 'what is the architecture of component X', "
        "'which routes/handlers/middleware/env vars does X have', 'what runs in GCP project Y' (VI: 'kiến trúc', 'gồm những gì', 'route nào', "
        "'middleware nào', 'provision gì'). → kb_neighbors(id='comp:<proj>/<repo>', project=<proj>, depth=2..3). "
        "edge_types filters (e.g. ['HAS_CODE','CONTAINS','ROUTES_TO','WRAPPED_BY','USES_ENV']), direction out|in|both, depth 1..3, "
        "layer any|knowledge|code, limit_nodes (default 60; code files beyond it are collapsed per directory). "
        "Nodes carry evidence 'file:line [verification|commit]' (code nodes: ':line [commit]' — the file is in the id); "
        "edges are compact arrays [src, TYPE, dst, props?]. Open exactly the evidence location for details."))
    def kb_neighbors(id: str, project: str = "*", edge_types: list[str] | None = None, direction: str = "both",
                     depth: int = 1, layer: str = "any", limit_nodes: int = 60) -> str:
        return dump(tools.kb_neighbors(id, project, edge_types, direction, depth, layer, limit_nodes))

    @mcp.tool(name="kb_impact", description=(
        "USE FIRST for change/impact questions: 'if X changes / is rotated / is removed, what depends on it', 'who uses env var / secret / package Y' "
        "(VI: 'đổi X ảnh hưởng gì', 'rotate secret', 'xoá được không', 'ai đang dùng'). Reverse reachability → everything that points to X within max_depth, "
        "each with its shortest path (e.g. 'file → USES_ENV → envvar → RESOLVES_TO → secret'), grouped by project or type. "
        "direction 'in' (default) = dependents of X; 'out' = what X depends on. stop_types stops expansion (default ['Project'])."))
    def kb_impact(id: str, project: str = "*", direction: str = "in", max_depth: int = 4,
                  stop_types: list[str] | None = None, group_by: str = "project") -> str:
        return dump(tools.kb_impact(id, project, direction, max_depth, stop_types, group_by))

    @mcp.tool(name="kb_trace", description=(
        "USE FIRST when debugging a flow: 'form/page X submits to where?', 'which controller/service handles request Y?', 'where does the 500 come from?' "
        "(VI: 'form gọi vào đâu', 'đi qua những đâu', 'controller/model nào xử lý', 'debug lỗi từ form'). "
        "Follow a request flow across repos of ONE project: UI component/form → HTTP call → API route → controller → service. "
        "from_node: id or fuzzy name (e.g. 'contact-form'); to_node optional; via: edge types in priority order "
        "(default CALLS_HTTP, CALLS, ROUTES_TO, WRAPPED_BY, IMPORTS, USES_ENV). Returns up to max_paths paths with evidence per hop; "
        "edge_props.confidence 'medium' or match 'prefix'/'hostname' means a heuristic link — say so. Use for debugging questions like "
        "'submitting form X goes where?'."))
    def kb_trace(project: str, from_node: str, to_node: str | None = None, via: list[str] | None = None,
                 max_depth: int = 8, max_paths: int = 3) -> str:
        return dump(tools.kb_trace(project, from_node, to_node, via, max_depth, max_paths))

    @mcp.tool(name="kb_find", description=(
        "USE FIRST for cross-project / inventory questions: 'which projects use package X / middleware Y / call host Z / read env var W / "
        "provision terraform resource T', 'find nodes of type T matching regex' (VI: 'dự án nào dùng', 'ở đâu có', 'liệt kê'). "
        "Generic filter: query = regex on label/id, type = node type (Package, Middleware, Host, TfResourceType, EnvVarName, Integration, "
        "Component, Secret, Route, Symbol, ...), props = {key: regex}. project='*' searches the global catalog (knowledge + catalog layers); "
        "a slug searches that partition including code. Category hits include used_by (project, component, edge props such as version/routes)."))
    def kb_find(query: str | None = None, type: str | None = None, project: str = "*", props: dict | None = None,
                layer: str = "any", limit: int = 30) -> str:
        return dump(tools.kb_find(query, type, project, props, layer, limit))

    @mcp.tool(name="kb_compare", description=(
        "Comparison table across projects for one category type: rows = (project, component, item, edge props). "
        "E.g. type='Middleware', query='rate|helmet|cors' → security middleware per component with route counts; type='Package', query='^next$|^nuxt$' → "
        "framework versions per component (VI: 'so sánh các dự án', 'dự án cũ đang xài bao nhiêu', 'ngoài X còn áp dụng gì')."))
    def kb_compare(type: str, query: str | None = None, project: str = "*", prop_keys: list[str] | None = None, limit: int = 60) -> str:
        return dump(tools.kb_compare(type, query, project, prop_keys, limit))

    @mcp.tool(name="kb_status", description=(
        "Freshness check — call when a result carries kb_index_stale or code_graph_stale, or before advising on something risky: "
        "lists KB docs newer than the graph build and components whose code graph HEAD differs from the local repo HEAD. "
        "Fix is always the same single command: `python3 knowledge-base/scripts/kb_refresh.py` (VI: 'graph có cũ không', 'cần build lại chưa')."))
    def kb_status() -> str:
        return dump(tools.kb_status())

    @mcp.tool(name="kb_sql", description=(
        "Compose a NEW question the other tools do not cover: read-only SQL (single SELECT/WITH, recursive CTE allowed, ≤5 s, ≤500 rows) "
        "over one project's graph mirror, or project='*' for the global knowledge+catalog graph. "
        "Schema: nodes(id,type,label,layer,props JSON,ev_file,ev_line,ev_verification,ev_commit); "
        "edges(src,type,dst,props JSON,ev_file,ev_line,ev_verification,ev_commit); "
        "views v_component(id,component,repo_url,my_role,node_engine,routes,files), v_route(id,method,pattern,framework,kind,file,line,handler,middlewares), "
        "v_symbol(id,name,kind,signature,loc,exported,resource_type,attrs), v_envvar(id,name,url_values), v_httpcall(id,method,url_norm,base,count,sites), "
        "v_secret(id,name,locations,roles,env_vars), v_package(component_id,package,version,declared,importing_files). "
        "props are JSON: json_extract(props,'$.key'). Node id prefixes: proj:, comp:<proj>/<repo>, env:, secret:, adr:, code:, sym:, route:, envvar:, http:, "
        "pkg:, mw:, host:, tfres:, envname:. Edge types: HAS_COMPONENT, HAS_ENV, RUNS_ON, HOSTED_IN, INTEGRATES_WITH, USES_SECRET, DEFINES_SECRET, STORED_IN, "
        "AFFECTS, HAS_CODE, CONTAINS, IMPORTS, EXTENDS, ROUTES_TO, WRAPPED_BY, USES_ENV, CALLS_HTTP, CALLS, RESOLVES_TO, PROVISIONS, ENTRYPOINT, "
        "USES_PACKAGE, USES_MIDDLEWARE, CALLS_HOST, USES_TF_RESOURCE, USES_ENV_NAME. Example: which components wrap >10 routes with cors → "
        "SELECT src, json_extract(props,'$.routes') r FROM edges WHERE type='USES_MIDDLEWARE' AND dst='mw:cors' AND r>10."))
    def kb_sql(project: str, sql: str, limit: int = 200) -> str:
        return dump(tools.kb_sql(project, sql, limit))

    return mcp


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=None, help="kb-mcp.config.yaml (kb_root, graph_dir, repos, token_budget)")
    parser.add_argument("--selftest", action="store_true", help="load graphs, run one query, print, exit (no MCP)")
    args = parser.parse_args()
    config = load_config(args.config)
    if args.selftest:
        tools = build_tools(config)
        print(json.dumps({"config": config.get("_source"), "projects": tools.store.projects(),
                          "sample": tools.kb_entity("contact-api", "*")}, ensure_ascii=False, indent=1))
        return
    print(f"kb-graph: config={config.get('_source')}", file=sys.stderr)
    create_server(config).run(transport="stdio")


if __name__ == "__main__":
    main()

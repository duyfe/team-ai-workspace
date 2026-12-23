"""Global catalog (v2-A, 2026-09-23): cross-project facts derived from each component's code graph, expressed as
edges from the Component to *shared category nodes* (layer "catalog"). Category nodes carry no project internals, so
they can live in _global.json without breaking per-project isolation (G-D): "which projects use X" is answered here.

  USES_PACKAGE     Component → pkg:<name>        props: version (package.json), importing_files
  USES_MIDDLEWARE  Component → mw:<name>         props: routes (how many routes it wraps)
  CALLS_HOST       Component → host:<hostname>   props: via (literal | envvar:<NAME>), calls
  USES_TF_RESOURCE Component → tfres:<type>      props: count
  USES_ENV_NAME    Component → envname:<NAME>    props: files
Component props gain code_summary {files, symbols, routes, env_vars, http_calls, head} and node_engine.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

from .schema import Edge, Evidence, Graph, Node

LAYER = "catalog"
FRAMEWORKS = {"next", "nuxt", "vue", "react", "express", "fastify", "hono", "firebase-functions",
              "@google-cloud/functions-framework", "contentful", "contentful-management", "axios", "typescript"}
_SKIP_MW = re.compile(r"^(//|<|\.\.\.)")


def _mw_name(raw: str) -> str | None:
    name = raw.strip()
    if not name or _SKIP_MW.match(name):
        return None
    if " " in name:  # path-scoped middleware "/settings mwAuthHeader()"
        name = name.split()[-1]
    name = name.removesuffix("()")
    return name if re.match(r"^[\w.$]+$", name) else None


def _add(graphs: list[Graph], node: Node, edge: Edge) -> None:
    for g in graphs:
        g.add_node(node)
        g.add_edge(edge)


def build_catalog(slug: str, comp: str, comp_id: str, doc: dict, targets: list[Graph]) -> dict:
    """Derive catalog nodes/edges for one component code graph into every graph in `targets`."""
    ev = Evidence(file=doc.get("_file", ""), line=None, commit=doc.get("generated_from"))
    nodes = doc.get("nodes", [])
    edges = doc.get("edges", [])
    stats: dict = {"packages": 0, "middlewares": 0, "hosts": 0, "tf_types": 0, "env_names": 0}

    # component summary props (merged into the existing Component node by Graph.add_node)
    types = {}
    for n in nodes:
        types[n["type"]] = types.get(n["type"], 0) + 1
    deps: dict[str, str] = {}
    engines: dict = {}
    for root in (doc.get("repo") or {}).get("app_roots", []):
        deps.update(root.get("dependencies") or {})
        engines.update(root.get("engines") or {})
    summary = {"files": types.get("CodeFile", 0), "symbols": types.get("Symbol", 0), "routes": types.get("Route", 0),
               "env_vars": types.get("EnvVar", 0), "http_calls": types.get("HttpCall", 0), "head": (doc.get("generated_from") or "")[:7]}
    comp_props = {"code_summary": summary}
    if engines.get("node"):
        comp_props["node_engine"] = str(engines["node"])
    for g in targets:
        g.add_node(Node(id=comp_id, type="Component", label=comp, layer="knowledge", props=comp_props, evidence=None))

    # packages: imported (pkg:* nodes) ∪ declared (package.json) — version from package.json when known
    importing: dict[str, int] = {}
    for e in edges:
        if e["type"] == "IMPORTS" and e["dst"].startswith("pkg:"):
            importing[e["dst"][4:]] = importing.get(e["dst"][4:], 0) + 1
    for name in sorted(set(importing) | set(deps)):
        if name in ("node", "."):
            continue
        props = {}
        if name in deps:
            props["version"] = str(deps[name])
        if name in importing:
            props["importing_files"] = importing[name]
        props["declared"] = name in deps
        if name in FRAMEWORKS:
            props["framework"] = True
        _add(targets, Node(id=f"pkg:{name}", type="Package", label=name, layer=LAYER, props={}, evidence=ev),
             Edge(comp_id, f"pkg:{name}", "USES_PACKAGE", props, ev))
        stats["packages"] += 1

    # middlewares from Route props
    mw_counts: dict[str, int] = {}
    for n in nodes:
        if n["type"] == "Route":
            for raw in n["props"].get("middlewares", []):
                name = _mw_name(raw)
                if name:
                    mw_counts[name] = mw_counts.get(name, 0) + 1
    for name, count in sorted(mw_counts.items()):
        _add(targets, Node(id=f"mw:{name}", type="Middleware", label=name, layer=LAYER, props={}, evidence=ev),
             Edge(comp_id, f"mw:{name}", "USES_MIDDLEWARE", {"routes": count}, ev))
        stats["middlewares"] += 1

    # hosts from HttpCall (literal) and EnvVar url_values
    hosts: dict[str, dict] = {}
    for n in nodes:
        if n["type"] == "HttpCall" and n["props"].get("base") == "literal":
            host = urlparse(n["props"].get("url_norm", "")).netloc.lower()
            if host:
                entry = hosts.setdefault(host, {"via": set(), "calls": 0})
                entry["via"].add("literal")
                entry["calls"] += int(n["props"].get("count", 1))
        elif n["type"] == "EnvVar":
            for url in (n["props"].get("url_values") or {}).values():
                host = urlparse(url).netloc.lower()
                if host:
                    entry = hosts.setdefault(host, {"via": set(), "calls": 0})
                    entry["via"].add(f"envvar:{n['props'].get('name', n['label'])}")
    for host, entry in sorted(hosts.items()):
        _add(targets, Node(id=f"host:{host}", type="Host", label=host, layer=LAYER, props={}, evidence=ev),
             Edge(comp_id, f"host:{host}", "CALLS_HOST", {"via": sorted(entry["via"]), "calls": entry["calls"]}, ev))
        stats["hosts"] += 1

    # terraform resource types
    tf: dict[str, int] = {}
    for n in nodes:
        if n["type"] == "Symbol" and n["props"].get("kind") == "resource":
            rtype = str(n["props"].get("resource_type") or "")
            if rtype:
                tf[rtype] = tf.get(rtype, 0) + 1
    for rtype, count in sorted(tf.items()):
        _add(targets, Node(id=f"tfres:{rtype}", type="TfResourceType", label=rtype, layer=LAYER, props={}, evidence=ev),
             Edge(comp_id, f"tfres:{rtype}", "USES_TF_RESOURCE", {"count": count}, ev))
        stats["tf_types"] += 1

    # env var names (cross-project "who reads RECAPTCHA_SECRET_KEY")
    env_files: dict[str, int] = {}
    for e in edges:
        if e["type"] == "USES_ENV":
            name = e["dst"].rsplit(":", 1)[-1]
            env_files[name] = env_files.get(name, 0) + 1
    for name, count in sorted(env_files.items()):
        _add(targets, Node(id=f"envname:{name}", type="EnvVarName", label=name, layer=LAYER, props={}, evidence=ev),
             Edge(comp_id, f"envname:{name}", "USES_ENV_NAME", {"files": count}, ev))
        stats["env_names"] += 1
    return stats

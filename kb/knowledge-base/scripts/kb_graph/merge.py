"""Merge step (KB_GRAPH_SPEC.md §2.4 bridge edges, KB_GRAPH_UPGRADE_PLAN.md §3.2/§3.3): per project, load the
component code graphs from graph/code/<proj>--<comp>.json into the partition and derive bridge edges.

  HAS_CODE     Component → CodeDir root            (component name ↔ file name; remote slug ↔ repo_url checked)
  RESOLVES_TO  EnvVar → Secret                     (secrets[].env_var declared → match "declared"; same name → "name")
  CALLS        HttpCall → Route | Integration      (call_matcher: env URL hostname ↔ environments.<env>.url,
                                                    base path from the env value, relative → same component,
                                                    literal → env urls, else integration token in the URL)
  PROVISIONS   Symbol(kind=resource) → Secret | EnvInstance   (tf_matcher: secret_id / service name + gcp_project)
Nothing here is guessed: every heuristic edge carries props.match + props.confidence.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

from . import ids
from .catalog import build_catalog
from .schema import Edge, Evidence, Graph, Node

SECRET_NAME_RE = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|PRIVATE", re.I)
ENV_BASE_RE = re.compile(r"^envvar:(\w+)$")


# ---------------------------------------------------------------- loading
def load_code_graphs(kb_root: Path, slug: str) -> dict[str, dict]:
    """component → code graph doc for graph/code/<slug>--*.json."""
    out: dict[str, dict] = {}
    code_dir = kb_root / "graph" / "code"
    if not code_dir.is_dir():
        return out
    for path in sorted(code_dir.glob(f"{slug}--*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        comp = path.stem[len(slug) + 2:]
        doc["_file"] = str(path.relative_to(kb_root))
        out[comp] = doc
    return out


def _node(d: dict) -> Node:
    ev = d.get("evidence")
    return Node(id=d["id"], type=d["type"], label=d["label"], layer=d.get("layer", "code"), props=d.get("props") or {},
                evidence=Evidence(**ev) if ev else None)


def _edge(d: dict) -> Edge:
    ev = d.get("evidence")
    return Edge(src=d["src"], dst=d["dst"], type=d["type"], props=d.get("props") or {},
                evidence=Evidence(**ev) if ev else None)


# ---------------------------------------------------------------- path matching
def normalize_path(path: str) -> str:
    path = path.split("?", 1)[0]
    segments = []
    for seg in path.strip("/").split("/"):
        if not seg:
            continue
        if seg.startswith("{*") or seg == "*" or seg.startswith("*") or seg.startswith("[...") or seg.startswith("[[..."):
            segments.append("{*}")
        elif seg.startswith((":", "{", "[")) or "{" in seg:
            segments.append("{p}")
        else:
            segments.append(seg)
    return "/" + "/".join(segments)


def _segments_match(pattern: str, path: str) -> str:
    """Segment-wise match of a normalized route pattern against a normalized call path → exact|fuzzy|none.
    fuzzy = the call has a placeholder {p} where the route has a literal segment (call `/{p}/contact` vs `/jp/contact`)."""
    pseg = [s for s in pattern.split("/") if s]
    cseg = [s for s in path.split("/") if s]
    fuzzy = False
    for i, ps in enumerate(pseg):
        if ps == "{*}":
            return ("fuzzy" if fuzzy else "exact") if i == len(pseg) - 1 and len(cseg) >= i else "none"
        if i >= len(cseg):
            return "none"
        if ps == "{p}":
            continue
        if cseg[i] == "{p}":
            fuzzy = True
            continue
        if ps != cseg[i]:
            return "none"
    if len(cseg) != len(pseg):
        return "none"
    return "fuzzy" if fuzzy else "exact"


def match_route(method: str, path: str, routes: list[Node]) -> tuple[Node | None, str, str]:
    """→ (route, match, confidence): exact/high, prefix/medium (catch-all route), none."""
    norm = normalize_path(path)
    best: tuple[Node | None, str, str] = (None, "none", "")
    for route in sorted(routes, key=lambda r: r.id):
        rmethod = route.props.get("method", "")
        if rmethod not in (method, "ALL"):
            continue
        rnorm = normalize_path(route.props.get("pattern", ""))
        outcome = _segments_match(rnorm, norm)
        if outcome == "exact":
            if rnorm.endswith("{*}") and rnorm != norm:
                if best[0] is None:
                    best = (route, "prefix", "medium")
                continue
            return route, "exact", "high"
        if outcome == "fuzzy" and best[0] is None:
            best = (route, "param-wildcard", "medium")
    return best


# ---------------------------------------------------------------- merge
class Merger:
    def __init__(self, slug: str, part: Graph, knowledge: Graph, notes: list[str]):
        self.slug = slug
        self.part = part
        self.knowledge = knowledge
        self.notes = notes
        self.report: dict = {"code_graphs": {}, "unmatched_calls": [], "dynamic_calls": 0, "calls": 0,
                             "env_without_secret": [], "secret_without_env": [], "tf_unmatched": [], "catalog": {}}

    # ---- knowledge lookups
    def component_nodes(self) -> dict[str, Node]:
        return {n.id.split("/", 1)[1]: n for n in self.part.nodes.values() if n.type == "Component" and ids.project_of(n.id) == self.slug}

    def env_url_hosts(self) -> dict[str, list[tuple[str, str, str]]]:
        """hostname → [(component, env, url)] from EnvInstance props.url."""
        out: dict[str, list[tuple[str, str, str]]] = {}
        for n in self.part.nodes.values():
            if n.type != "EnvInstance" or not n.props.get("url"):
                continue
            rest = n.id.split(":", 1)[1]  # <proj>/<comp>@<env>
            comp_env = rest.split("/", 1)[1]
            comp, _, env = comp_env.rpartition("@")
            host = urlparse(str(n.props["url"])).netloc.lower()
            if host:
                out.setdefault(host, []).append((comp, env, str(n.props["url"])))
        return out

    def routes_of(self, comp: str, api_only: bool = False) -> list[Node]:
        prefix = f"route:{self.slug}/{comp}:"
        return [n for n in self.part.nodes.values() if n.type == "Route" and n.id.startswith(prefix)
                and not (api_only and n.props.get("kind") == "page")]

    def integrations_of(self, comp: str) -> list[str]:
        cid = ids.component_id(self.slug, comp)
        return [e.dst for e in self.part.edges if e.src == cid and e.type == "INTEGRATES_WITH" and e.dst.startswith("intg:")]

    def declared_secret_envs(self, comp: str) -> dict[str, str]:
        """env_var name → secret id declared in the component's secrets: block."""
        cid = ids.component_id(self.slug, comp)
        return {e.props["env_var"]: e.dst for e in self.part.edges
                if e.src == cid and e.type in ("USES_SECRET", "DEFINES_SECRET") and e.props.get("env_var")}

    # ---- steps
    def merge_component(self, comp: str, doc: dict) -> None:
        comps = self.component_nodes()
        comp_node = comps.get(comp)
        if comp_node is None:
            self.notes.append(f"{self.slug}: code graph for unknown component '{comp}' ({doc.get('_file')}) — skipped")
            return
        for nd in doc.get("nodes", []):
            owner = ids.project_of(nd["id"])
            if owner is not None and owner != self.slug:
                self.part.errors.append(f"code graph {doc.get('_file')} contains foreign id {nd['id']}")
                return
            self.part.add_node(_node(nd))
        for ed in doc.get("edges", []):
            self.part.add_edge(_edge(ed))
        head = doc.get("generated_from")
        ev = Evidence(file=doc.get("_file", ""), line=None, commit=head)
        root_id = f"code:{self.slug}/{comp}:."
        if root_id in self.part.nodes:
            self.part.add_edge(Edge(comp_node.id, root_id, "HAS_CODE", {"generated_from": head, "dirty": doc.get("dirty", False),
                                                                          "generated_at": doc.get("generated_at"), "remote": (doc.get("repo") or {}).get("remote")}, ev))
        remote = (doc.get("repo") or {}).get("remote")
        repo_url = comp_node.props.get("repo_url")
        if remote and repo_url and ids.norm(re.sub(r"^(git@[^:]+:|[a-z]+://[^/]+/)", "", repo_url).removesuffix(".git")) != remote:
            self.notes.append(f"{self.slug}/{comp}: code graph remote '{remote}' ≠ _meta.yaml repo_url '{repo_url}'")
        self.report["code_graphs"][comp] = {"generated_from": head, "dirty": doc.get("dirty", False), "generated_at": doc.get("generated_at"),
                                            "nodes": len(doc.get("nodes", [])), "edges": len(doc.get("edges", [])), "file": doc.get("_file")}
        self._resolve_secrets(comp)
        self._match_calls(comp)
        self._match_terraform(comp)
        # v2-A: cross-project catalog into the global graph (and the partition, for kb_entity summaries)
        self.report["catalog"][comp] = build_catalog(self.slug, comp, comp_node.id, doc, [self.knowledge, self.part])

    def _resolve_secrets(self, comp: str) -> None:
        declared = self.declared_secret_envs(comp)
        prefix = f"envvar:{self.slug}/{comp}:"
        seen_env: set[str] = set()
        for n in list(self.part.nodes.values()):
            if n.type != "EnvVar" or not n.id.startswith(prefix):
                continue
            name = n.id[len(prefix):]
            seen_env.add(name)
            target, match = None, None
            if name in declared:
                target, match = declared[name], "declared"
            elif ids.secret_id(self.slug, name) in self.part.nodes:
                target, match = ids.secret_id(self.slug, name), "name"
            if target:
                self.part.add_edge(Edge(n.id, target, "RESOLVES_TO", {"match": match}, n.evidence))
            elif SECRET_NAME_RE.search(name):
                self.report["env_without_secret"].append(f"{comp}:{name}")
        for env_name, secret in declared.items():
            if env_name not in seen_env:
                self.report["secret_without_env"].append(f"{comp}:{env_name} → {secret}")

    def _match_calls(self, comp: str) -> None:
        hosts = self.env_url_hosts()
        integrations = self.integrations_of(comp)
        prefix = f"http:{self.slug}/{comp}:"
        for call in list(self.part.nodes.values()):
            if call.type != "HttpCall" or not call.id.startswith(prefix):
                continue
            self.report["calls"] += 1
            base = str(call.props.get("base", ""))
            method = str(call.props.get("method", "GET"))
            url_norm = str(call.props.get("url_norm", ""))
            if base == "dynamic" or url_norm == "<dynamic>":
                self.report["dynamic_calls"] += int(call.props.get("count", 1))
                continue
            candidates: list[tuple[str, str, str, str]] = []  # (target comp, path, match kind, env)
            if base == "relative":
                candidates.append((comp, url_norm, "relative", ""))
            elif base.startswith("runtime-config:"):
                self.report["unmatched_calls"].append(f"{comp}: {method} {url_norm} [{base}] — base URL từ runtime config, không resolve tĩnh")
                continue
            elif base == "literal":
                parsed = urlparse(url_norm)
                for tcomp, env, _ in hosts.get(parsed.netloc.lower(), []):
                    candidates.append((tcomp, parsed.path or "/", "literal", env))
            elif ENV_BASE_RE.match(base):
                env_name = ENV_BASE_RE.match(base).group(1)
                env_node = self.part.nodes.get(f"envvar:{self.slug}/{comp}:{env_name}")
                url_values = (env_node.props.get("url_values") or {}) if env_node else {}
                tail = url_norm[len("{" + env_name + "}"):]
                for _, value in sorted(url_values.items()):
                    parsed = urlparse(value)
                    base_path = parsed.path or "/"
                    full = (base_path.rstrip("/") + "/" + tail.lstrip("/")) if tail else base_path
                    for tcomp, env, _ in hosts.get(parsed.netloc.lower(), []):
                        candidates.append((tcomp, full, "envvar-resolved", env))
                    if not hosts.get(parsed.netloc.lower()):
                        intg = self._integration_for(parsed.netloc.lower() + parsed.path.lower(), integrations)
                        if intg:
                            self.part.add_edge(Edge(call.id, intg, "CALLS", {"match": "hostname", "confidence": "medium", "url": value}, call.evidence))
            matched = False
            hits: dict[str, dict] = {}  # route id → props (envs accumulate: dev + prod usually resolve to the same route)
            for tcomp, path, kind, env in candidates:
                route, match, confidence = match_route(method, path, self.routes_of(tcomp, api_only=True))
                if route is None:
                    continue
                props = hits.setdefault(route.id, {"match": kind if match == "exact" else match, "confidence": confidence, "path": path, "envs": []})
                if env and env not in props["envs"]:
                    props["envs"].append(env)
            for route_id, props in hits.items():
                if not props["envs"]:
                    props.pop("envs")
                self.part.add_edge(Edge(call.id, route_id, "CALLS", props, call.evidence))
                matched = True
            if not matched and base == "literal":
                intg = self._integration_for(url_norm.lower(), integrations)
                if intg:
                    self.part.add_edge(Edge(call.id, intg, "CALLS", {"match": "hostname", "confidence": "medium"}, call.evidence))
                    matched = True
            if not matched:
                self.report["unmatched_calls"].append(f"{comp}: {method} {url_norm} [{base}]")

    @staticmethod
    def _integration_for(url_lower: str, integrations: list[str]) -> str | None:
        for intg in sorted(integrations, key=len, reverse=True):
            token = intg.split(":", 1)[1]
            if len(token) >= 4 and token in url_lower:
                return intg
        return None

    def _match_terraform(self, comp: str) -> None:
        prefix = f"sym:{self.slug}/{comp}:"
        secrets = {n.label: n for n in self.part.nodes.values() if n.type == "Secret"}
        envs = [n for n in self.part.nodes.values() if n.type == "EnvInstance"]
        for n in list(self.part.nodes.values()):
            if n.type != "Symbol" or not n.id.startswith(prefix) or n.props.get("kind") != "resource":
                continue
            rtype = str(n.props.get("resource_type", ""))
            attrs = n.props.get("attrs") or {}
            project = str(attrs.get("project", "") or "")
            matched = False
            if rtype == "google_secret_manager_secret":
                sid = attrs.get("secret_id")
                if sid and sid in secrets:
                    self.part.add_edge(Edge(n.id, secrets[sid].id, "PROVISIONS", {"match": "secret_id", "confidence": "high" if project else "medium", "gcp_project": project or None}, n.evidence))
                    matched = True
            elif rtype in ("google_cloud_run_service", "google_cloud_run_v2_service", "google_cloudfunctions_function", "google_cloudfunctions2_function"):
                name = attrs.get("name")
                for env in envs:
                    if name and env.props.get("gcp_project") == project and name in (env.props.get("service_name"), env.props.get("function_name")):
                        self.part.add_edge(Edge(n.id, env.id, "PROVISIONS", {"match": "gcp_project+name", "confidence": "high"}, n.evidence))
                        matched = True
            elif rtype == "google_app_engine_application":
                # project-level resource: only the GAE-runtime environments of that GCP project are provisioned by it
                for env in envs:
                    if env.props.get("gcp_project") == project and env.props.get("runtime") == "gae":
                        self.part.add_edge(Edge(n.id, env.id, "PROVISIONS", {"match": "gcp_project+runtime", "confidence": "medium"}, n.evidence))
                        matched = True
            else:
                continue
            if not matched:
                self.report["tf_unmatched"].append(f"{comp}: {rtype} {n.label}" + (f" (project {project})" if project else ""))


def merge_project(slug: str, part: Graph, knowledge: Graph, kb_root: Path, notes: list[str]) -> dict:
    merger = Merger(slug, part, knowledge, notes)
    for comp, doc in load_code_graphs(kb_root, slug).items():
        merger.merge_component(comp, doc)
    return merger.report

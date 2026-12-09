"""Knowledge layer: validated index (frontmatter + _meta.yaml) → nodes/edges (KB_GRAPH_SPEC.md §2.4, §3.1).

Derive-only: nothing here is hand-edited. Every node/edge carries evidence = KB file, best-effort
line, and the verification status of that file:
  - `verification.status` when the file has one;
  - else `verified` for origin repo-code, `unverified` for other imported origins;
  - else `untracked` for hand-maintained files without `source` (_meta.yaml, most ADRs). `untracked`
    is not a caveat (2026-09-22).
Markdown files are not nodes: their attributes attach to Component / EnvInstance / Project.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from . import ids
from .schema import Edge, Evidence, Graph, Node
from .yaml_lines import key_lines

LAYER = "knowledge"
_SCALARS = (str, int, float, bool, date)


def _scalar(value):
    return value.isoformat() if isinstance(value, date) else value


class KnowledgeBuilder:
    def __init__(self, index: dict, kb_root: Path):
        self.index = index
        self.kb_root = Path(kb_root)
        self.graph = Graph()
        self.notes: list[str] = []  # non-blocking observations for _build-report.md
        self._lines: dict[str, dict[str, int]] = {}
        # project slug -> normalized component names (folders ∪ repos)
        self.components: dict[str, set[str]] = {
            slug: {ids.norm(c) for c in (node.get("components") or {})} | {ids.norm(c) for c in (node.get("repos") or {})}
            for slug, node in index.items()
        }

    # ------------------------------------------------------------------ helpers
    def lines(self, rel_path: str, frontmatter: bool = True) -> dict[str, int]:
        if rel_path not in self._lines:
            try:
                text = (self.kb_root / rel_path).read_text(encoding="utf-8")
            except OSError:
                text = ""
            self._lines[rel_path] = key_lines(text, frontmatter=frontmatter)
        return self._lines[rel_path]

    @staticmethod
    def verification_of(entry: dict) -> str:
        status = (entry.get("verification") or {}).get("status")
        if status:
            return status
        source = entry.get("source") or {}
        if source.get("origin") == "repo-code":
            return "verified"
        return "unverified" if source else "untracked"

    def node(self, **kw) -> Node:
        return self.graph.add_node(Node(layer=LAYER, **kw))

    def edge(self, src: str, dst: str, etype: str, evidence: Evidence, props: dict | None = None) -> Edge:
        return self.graph.add_edge(Edge(src=src, dst=dst, type=etype, props=props or {}, evidence=evidence))

    # ------------------------------------------------------------------ build
    def build(self) -> Graph:
        for slug in sorted(self.index):
            self._project(slug, self.index[slug])
        return self.graph

    def _project(self, slug: str, pnode: dict) -> None:
        meta_rel = f"projects/{slug}/_meta.yaml"
        meta_lines = self.lines(meta_rel, frontmatter=False)
        pid = ids.project_id(slug)
        props = {k: pnode[k] for k in ("client_dept", "pj_code") if pnode.get(k)}
        for env, url in (pnode.get("urls") or {}).items():
            if isinstance(url, _SCALARS):
                props[f"url_{env}"] = url
        meta_ev = Evidence(file=meta_rel, line=meta_lines.get("project", 1), verification="untracked")
        self.node(id=pid, type="Project", label=slug, props=props, evidence=meta_ev)

        repos = pnode.get("repos") or {}
        components = pnode.get("components") or {}
        for comp in sorted(set(components) | set(repos)):
            repo = repos.get(comp) or {}
            cprops = {k: repo[k] for k in ("repo_url", "mirror_url", "my_role") if repo.get(k)}
            line = meta_lines.get(f"repos.{comp}")
            ev = Evidence(file=meta_rel if line else f"projects/{slug}/{comp}/", line=line, verification="untracked")
            cid = ids.component_id(slug, comp)
            self.node(id=cid, type="Component", label=comp, props=cprops, evidence=ev)
            self.edge(pid, cid, "HAS_COMPONENT", ev)
            for dev in repo.get("primary_devs") or []:
                did = ids.dev_id(dev)
                self.node(id=did, type="Dev", label=str(dev), props={}, evidence=ev)
                self.edge(cid, did, "AUTHORED_BY", ev)
            cdata = components.get(comp) or {}
            for entry in cdata.get("files", []):
                self._component_file(slug, comp, cid, entry)
            for entry in cdata.get("decisions", []):
                self._adr(slug, entry, targets=[cid])

        for entry in pnode.get("files", []):
            self._source_doc(entry, owner=pid)
            tags = entry.get("tags") or []
            if tags:
                self.node(id=pid, type="Project", label=slug, props={"tags": [str(t) for t in tags]}, evidence=meta_ev)
        for entry in pnode.get("decisions", []):
            targets = []
            for comp in entry.get("affects") or []:
                if ids.norm(comp) in self.components[slug]:
                    targets.append(ids.component_id(slug, comp))
                else:
                    self.notes.append(f"{entry['path']}: affects '{comp}' is not a component of {slug} — edge skipped")
            if not targets:
                # Project-level ADR without resolvable `affects`: attach to the project so it is reachable.
                self.notes.append(f"{entry['path']}: project-level ADR without resolvable affects — attached to {pid}")
                targets = [pid]
            self._adr(slug, entry, targets=targets)

    def _component_file(self, slug: str, comp: str, cid: str, entry: dict) -> None:
        rel = entry["path"]
        lines = self.lines(rel)
        ver = self.verification_of(entry)
        file_ev = Evidence(file=rel, line=1, verification=ver)

        cprops = {"docs": [rel]}
        if entry.get("scope"):
            cprops["scopes"] = [str(entry["scope"])]
        if entry.get("tags"):
            cprops["tags"] = [str(t) for t in entry["tags"]]
        self.node(id=cid, type="Component", label=comp, props=cprops, evidence=file_ev)

        environments = entry.get("environments") or {}
        for env, fields in environments.items():
            if not isinstance(fields, dict):
                continue
            eid = ids.env_id(slug, comp, env)
            ev = Evidence(file=rel, line=lines.get(f"environments.{env}"), verification=ver)
            scalars = {k: _scalar(v) for k, v in fields.items() if isinstance(v, _SCALARS)}
            existing = self.graph.nodes.get(eid)
            if existing is not None:
                for key, value in scalars.items():
                    if key in existing.props and existing.props[key] != value:
                        self.notes.append(
                            f"env field conflict {eid}.{key}: {existing.props[key]!r} ({existing.evidence.file}) "
                            f"vs {value!r} ({rel}) — first wins")
            self.node(id=eid, type="EnvInstance", label=f"{comp}@{env}", props=scalars, evidence=ev)
            self.edge(cid, eid, "HAS_ENV", ev)
            if fields.get("runtime"):
                rid = ids.runtime_id(fields["runtime"])
                rev = Evidence(file=rel, line=lines.get(f"environments.{env}.runtime"), verification=ver)
                self.node(id=rid, type="Runtime", label=str(fields["runtime"]), props={}, evidence=rev)
                self.edge(eid, rid, "RUNS_ON", rev)
            if fields.get("gcp_project"):
                gid = ids.gcp_id(fields["gcp_project"])
                gev = Evidence(file=rel, line=lines.get(f"environments.{env}.gcp_project"), verification=ver)
                self.node(id=gid, type="GcpProject", label=str(fields["gcp_project"]), props={}, evidence=gev)
                self.edge(eid, gid, "HOSTED_IN", gev)

        int_ev = Evidence(file=rel, line=lines.get("integrations"), verification=ver)
        for value in entry.get("integrations") or []:
            norm_value = ids.norm(value)
            if norm_value in self.components[slug] and norm_value != ids.norm(comp):
                # Cross-component reference inside the same project → Component→Component edge (2026-09-22).
                self.edge(cid, ids.component_id(slug, norm_value), "INTEGRATES_WITH", int_ev, {"match": "component-name"})
                continue
            iid = ids.integration_id(norm_value)
            self.node(id=iid, type="Integration", label=norm_value, props={}, evidence=int_ev)
            self.edge(cid, iid, "INTEGRATES_WITH", int_ev)
            others = sorted(s for s, comps in self.components.items() if s != slug and norm_value in comps)
            if others:
                self.notes.append(f"{rel}: integration '{value}' matches a component of another project {others} — "
                                  f"kept as Integration node (no cross-project edges)")

        for i, secret in enumerate(entry.get("secrets") or []):
            if not isinstance(secret, dict) or not secret.get("name"):
                continue
            sid = ids.secret_id(slug, secret["name"])
            sev = Evidence(file=rel, line=lines.get(f"secrets[{i}]"), verification=ver)
            role = secret.get("role") or "uses"
            sprops = {"locations": [secret.get("location")] if secret.get("location") else [],
                      "roles": [role],
                      "env_vars": [secret["env_var"]] if secret.get("env_var") else []}
            self.node(id=sid, type="Secret", label=str(secret["name"]), props=sprops, evidence=sev)
            etype = "DEFINES_SECRET" if role == "defines" else "USES_SECRET"
            eprops = {k: secret[k] for k in ("location", "env_var") if secret.get(k)}
            self.edge(cid, sid, etype, sev, eprops)
            if secret.get("location") == "secret-manager":
                envs = secret.get("envs") or list(environments.keys())
                for env in envs:
                    gcp = ((environments.get(env) or {}).get("gcp_project")
                           or (self.graph.nodes.get(ids.env_id(slug, comp, env)) or Node("", "", "", "")).props.get("gcp_project"))
                    if not gcp:
                        self.notes.append(f"{rel}: secret '{secret['name']}' env '{env}' has no gcp_project — STORED_IN skipped")
                        continue
                    gid = ids.gcp_id(gcp)
                    self.node(id=gid, type="GcpProject", label=str(gcp), props={}, evidence=sev)
                    self.edge(sid, gid, "STORED_IN", sev, {"env": env})

        self._source_doc(entry, owner=cid)

    def _source_doc(self, entry: dict, owner: str) -> None:
        source = entry.get("source") or {}
        url = source.get("url")
        if not url or source.get("origin") == "repo-code":
            return  # repo-code "source" is the repo itself — already represented by the Component
        rel = entry["path"]
        did = ids.doc_id(url)
        ev = Evidence(file=rel, line=self.lines(rel).get("source"), verification=self.verification_of(entry), source_url=str(url))
        props = {k: _scalar(source[k]) for k in ("origin", "url", "source_updated", "imported") if source.get(k) is not None}
        label = f"{source.get('origin', 'doc')}:{str(url).rstrip('/').rsplit('/', 1)[-1][:48]}"
        self.node(id=did, type="SourceDoc", label=label, props=props, evidence=ev)
        self.edge(owner, did, "SOURCED_FROM", ev)

    def _adr(self, slug: str, entry: dict, targets: list[str]) -> None:
        rel = entry["path"]
        aid = ids.adr_id(rel)
        props = {k: _scalar(entry[k]) for k in ("type", "status", "date", "summary", "title") if entry.get(k) is not None}
        for key in ("tags", "prs", "environments_affected", "related", "affects"):
            if entry.get(key):
                props[key] = [str(v) for v in entry[key]]
        ev = Evidence(file=rel, line=1, verification=self.verification_of(entry))
        label = entry.get("title") or Path(rel).stem
        self.node(id=aid, type="ADR", label=str(label), props=props, evidence=ev)
        for target in targets:
            self.edge(aid, target, "AFFECTS", ev)

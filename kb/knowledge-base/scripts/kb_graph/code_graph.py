"""Code layer builder (KB_GRAPH_SPEC.md §3.2): repo scan → workspace detection → extractors → graph doc.

Derive-only from the working tree at HEAD (`git ls-files`; a non-git directory falls back to a filesystem
walk — used by the test fixture). No code bodies are stored: symbols carry a one-line signature and
file:line. Output is byte-stable for the same commit (nodes/edges sorted, `generated_at` = commit time).
"""
from __future__ import annotations

import fnmatch
import os
import posixpath
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .resolve import Resolver, load_jsonc
from .schema import Edge, Evidence, Graph, Node
from .tsq import LANG_BY_EXT
from .workspace import AppRoot, detect_app_roots, workspace_packages

LAYER = "code"
GENERATOR = "build_code_graph.py"
DEFAULT_EXCLUDES = ("node_modules", "dist", "build", ".next", ".nuxt", ".output", ".turbo", "coverage",
                    "vendor", "__generated__", "*.min.js", "*.map", ".git")
SOURCE_EXTS = set(LANG_BY_EXT) | {".py", ".tf", ".vue", ".sql", ".sh"}
CONFIG_BASENAMES = {"package.json", "tsconfig.json", "Dockerfile", "Makefile", "firebase.json", "turbo.json",
                    "pnpm-workspace.yaml", "next.config.ts", "next.config.js", "next.config.mjs",
                    "nuxt.config.ts", "nuxt.config.js", "action.yml", "action.yaml"}
CONFIG_DIR_HINTS = (".github/workflows/", ".github/actions/", "environments/", "enviroments/", "env/")
SIZE_LIMIT = 10 * 1024 * 1024


@dataclass
class RepoInfo:
    git: bool
    head: str | None
    dirty: bool
    commit_time: str | None
    remote: str | None


def _git(repo: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def normalize_remote(url: str | None) -> str | None:
    if not url:
        return None
    slug = re.sub(r"^(git@[^:]+:|[a-z]+://[^/]+/)", "", url.strip())
    return slug.removesuffix(".git").lower() or None


def git_info(repo: Path) -> RepoInfo:
    top = _git(repo, "rev-parse", "--show-toplevel")
    if not top or Path(top).resolve() != repo.resolve():
        return RepoInfo(git=False, head=None, dirty=False, commit_time=None, remote=None)
    status = _git(repo, "status", "--porcelain")
    return RepoInfo(git=True, head=_git(repo, "rev-parse", "HEAD"), dirty=bool(status),
                    commit_time=_git(repo, "show", "-s", "--format=%cI", "HEAD"),
                    remote=normalize_remote(_git(repo, "remote", "get-url", "origin")))


def _excluded(rel: str, excludes: tuple[str, ...]) -> bool:
    parts = rel.split("/")
    return any(fnmatch.fnmatch(part, pattern) for part in parts for pattern in excludes) \
        or any(fnmatch.fnmatch(rel, pattern) for pattern in excludes)


def list_files(repo: Path, info: RepoInfo, excludes: tuple[str, ...]) -> list[str]:
    if info.git:
        raw = _git(repo, "ls-files", "-z") or ""
        rels = [r for r in raw.split("\0") if r]
    else:
        rels = []
        for dirpath, dirnames, filenames in os.walk(repo):
            dirnames[:] = sorted(d for d in dirnames if d != ".git")
            for name in filenames:
                rels.append(os.path.relpath(os.path.join(dirpath, name), repo).replace(os.sep, "/"))
    return sorted(r for r in rels if not _excluded(r, excludes) and (repo / r).is_file())


class Context:
    """Shared state for extractors: repo files, parsed trees, resolver, graph, stats."""

    def __init__(self, repo: Path, project: str, component: str, info: RepoInfo, files: list[str],
                 app_roots: list[AppRoot], resolver: Resolver):
        self.repo = repo
        self.project = project
        self.component = component
        self.info = info
        self.files = files
        self.file_set = set(files)
        self.app_roots = app_roots
        self.resolver = resolver
        self.graph = Graph()
        self.parsed: dict[str, object] = {}  # rel → ParsedFile (extractors/ts_js.py)
        self.stats: dict[str, int] = defaultdict(int)
        self.notes: list[str] = []
        self._symbols: set[str] = set()
        self._bytes: dict[str, bytes] = {}

    # ---- io
    def read_bytes(self, rel: str) -> bytes:
        if rel not in self._bytes:
            try:
                self._bytes[rel] = (self.repo / rel).read_bytes()
            except OSError:
                self._bytes[rel] = b""
        return self._bytes[rel]

    def read(self, rel: str) -> str:
        return self.read_bytes(rel).decode("utf-8", "replace")

    def note(self, message: str) -> None:
        if len(self.notes) < 200:
            self.notes.append(message)

    # ---- ids (spec §2.3)
    @property
    def scope(self) -> str:
        return f"{self.project}/{self.component}"

    def file_id(self, rel: str) -> str:
        return f"code:{self.scope}:{rel}"

    def dir_id(self, rel: str) -> str:
        return f"code:{self.scope}:{rel or '.'}"

    def sym_id(self, rel: str, name: str) -> str:
        return f"sym:{self.scope}:{rel}#{name}"

    def route_id(self, method: str, pattern: str) -> str:
        return f"route:{self.scope}:{method} {pattern}"

    def envvar_id(self, name: str) -> str:
        return f"envvar:{self.scope}:{name}"

    def http_id(self, method: str, url_norm: str) -> str:
        return f"http:{self.scope}:{method} {url_norm}"

    def evidence(self, rel: str, line: int | None = None) -> Evidence:
        return Evidence(file=rel, line=line, commit=self.info.head)

    # ---- graph helpers
    def add_node(self, node_id: str, ntype: str, label: str, props: dict | None = None, evidence: Evidence | None = None) -> Node:
        return self.graph.add_node(Node(id=node_id, type=ntype, label=label, layer=LAYER, props=props or {}, evidence=evidence))

    def add_edge(self, src: str, dst: str, etype: str, evidence: Evidence, props: dict | None = None) -> Edge:
        return self.graph.add_edge(Edge(src=src, dst=dst, type=etype, props=props or {}, evidence=evidence))

    def add_file(self, rel: str, lang: str | None = None, loc: int | None = None) -> Node:
        props: dict = {}
        if lang:
            props["lang"] = lang
        if loc is not None:
            props["loc"] = loc
        return self.add_node(self.file_id(rel), "CodeFile", posixpath.basename(rel), props, self.evidence(rel))

    def add_symbol(self, rel: str, name: str, kind: str, line: int, signature: str, exported: bool, extra: dict | None = None) -> str | None:
        sid = self.sym_id(rel, name)
        if sid in self._symbols:
            return sid
        props = {"kind": kind, "signature": signature, "loc": f"{rel}:{line}", "exported": exported}
        if extra:
            props.update(extra)
        self.add_node(sid, "Symbol", name, props, self.evidence(rel, line))
        self.add_edge(self.file_id(rel), sid, "CONTAINS", self.evidence(rel, line))
        self._symbols.add(sid)
        return sid

    def has_symbol(self, rel: str, name: str) -> bool:
        return self.sym_id(rel, name) in self._symbols

    def app_root_of(self, rel: str) -> AppRoot | None:
        best = None
        for root in self.app_roots:
            if root.path == "" or rel == root.path or rel.startswith(root.path + "/"):
                if best is None or len(root.path) > len(best.path):
                    best = root
        return best


def detect_extractors(ctx: Context) -> list[str]:
    chosen = ["env_scan"]
    ts_files = [f for f in ctx.files if posixpath.splitext(f)[1] in LANG_BY_EXT]
    vue_files = [f for f in ctx.files if f.endswith(".vue")]
    texts = {f: ctx.read(f) for f in ts_files + vue_files}
    if ts_files or vue_files:
        chosen += ["ts_js", "http_call"]
    if vue_files:
        chosen.append("vue_sfc")
    if any(re.search(r"""from\s+['"]express['"]|require\(\s*['"]express['"]\s*\)""", t) for t in texts.values()):
        chosen.append("express")
    if any("next" in root.dependencies for root in ctx.app_roots):
        chosen.append("nextjs")
    if any(("firebase-functions" in t or "@google-cloud/functions-framework" in t) for t in texts.values()):
        chosen.append("firebase_functions")
    if any(f.endswith(".tf") for f in ctx.files):
        chosen.append("terraform")
    if any(f.endswith(".py") for f in ctx.files):
        chosen.append("python")
    if any(("content_type" in t or "ContentType(" in t) for t in texts.values()) or any("contentTypes" in ctx.read(f) for f in ctx.files if f.endswith(".json") and ("content" in f.lower() or "export" in f.lower()) and (ctx.repo / f).stat().st_size < 5_000_000):
        chosen.append("contentful")
    return chosen


def _is_config_file(rel: str) -> bool:
    base = posixpath.basename(rel)
    if base in CONFIG_BASENAMES or rel.endswith(".tf"):
        return True
    return any(rel.startswith(hint) or f"/{hint}" in rel for hint in CONFIG_DIR_HINTS) and rel.endswith((".yml", ".yaml", ".env"))


def add_structure(ctx: Context) -> None:
    """CodeDir tree + CONTAINS for every file that became a node; config files become CodeFile nodes too."""
    for rel in ctx.files:
        ext = posixpath.splitext(rel)[1]
        if _is_config_file(rel) or (ext in SOURCE_EXTS and ext not in LANG_BY_EXT):
            ctx.add_file(rel, lang=ext.lstrip(".") or "config")
    file_rels = [n.evidence.file for n in ctx.graph.nodes.values() if n.type == "CodeFile" and n.evidence]
    root_names = {r.path: r for r in ctx.app_roots}
    for rel in sorted(set(file_rels)):
        parent = posixpath.dirname(rel)
        child_id = ctx.file_id(rel)
        while True:
            props = {}
            if parent in root_names and (parent or len(ctx.app_roots) == 1):
                props = {"workspace": root_names[parent].name, "app_root": True}
            ctx.add_node(ctx.dir_id(parent), "CodeDir", posixpath.basename(parent) or ".", props, ctx.evidence(parent or "."))
            ctx.add_edge(ctx.dir_id(parent), child_id, "CONTAINS", ctx.evidence(parent or "."))
            if not parent:
                break
            child_id = ctx.dir_id(parent)
            parent = posixpath.dirname(parent)


def add_entrypoints(ctx: Context) -> None:
    """ENTRYPOINT CodeDir(app root) → CodeFile from package.json main and Dockerfile CMD/ENTRYPOINT."""
    for root in ctx.app_roots:
        targets: list[tuple[str, str]] = []
        pkg_rel = posixpath.join(root.path, "package.json") if root.path else "package.json"
        for key in ("main", "module"):
            value = root.package.get(key)
            if isinstance(value, str):
                found = ctx.resolver.try_source(root.path, value)
                if found:
                    targets.append((found, f"package.json {key}"))
        docker_rel = posixpath.join(root.path, "Dockerfile") if root.path else "Dockerfile"
        if docker_rel in ctx.file_set:
            for match in re.finditer(r"^(?:CMD|ENTRYPOINT)\s+(.*)$", ctx.read(docker_rel), flags=re.M):
                for token in re.findall(r"[\w./-]+\.(?:m?js|cjs|ts)", match.group(1)):
                    found = ctx.resolver.try_source(root.path, token)
                    if found:
                        targets.append((found, "Dockerfile"))
        for found, source in dict(targets).items():
            ctx.add_file(found)
            ctx.add_edge(ctx.dir_id(root.path), ctx.file_id(found), "ENTRYPOINT", ctx.evidence(pkg_rel if "package" in source else docker_rel), {"source": source})


def build_code_graph(repo_path: str | Path, project: str, component: str, extractors: list[str] | None = None,
                     excludes: tuple[str, ...] = DEFAULT_EXCLUDES) -> dict:
    from .extractors import EXTRACTORS, ORDER  # local import: extractors import Context from this module

    repo = Path(repo_path).expanduser().resolve()
    if not repo.is_dir():
        raise FileNotFoundError(f"repo not found: {repo}")
    info = git_info(repo)
    files = list_files(repo, info, excludes)

    def read(rel: str) -> str:
        try:
            return (repo / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    app_roots = detect_app_roots(set(files), read)
    resolver = Resolver(set(files), read, workspace_packages(app_roots))
    ctx = Context(repo, project, component, info, files, app_roots, resolver)
    chosen = extractors if extractors else detect_extractors(ctx)
    unknown = [name for name in chosen if name not in EXTRACTORS]
    if unknown:
        raise ValueError(f"unknown extractor(s): {unknown}; available: {sorted(EXTRACTORS)}")
    for name in ORDER:
        if name in chosen:
            EXTRACTORS[name](ctx)
    add_structure(ctx)
    add_entrypoints(ctx)
    ctx.stats["files_total"] = len(files)

    doc = ctx.graph.to_dict(layer=LAYER, generated_at=info.commit_time or "1970-01-01T00:00:00+00:00",
                            generator=GENERATOR, generated_from=info.head)
    doc["dirty"] = info.dirty
    doc["repo"] = {"remote": info.remote, "project": project, "component": component,
                   "app_roots": [{"path": r.path, "name": r.name,
                                  "dependencies": dict(sorted(r.dependencies.items())),
                                  "engines": r.package.get("engines") or {}} for r in app_roots]}
    doc["extractors"] = sorted(chosen)
    doc["stats"].update({k: ctx.stats[k] for k in sorted(ctx.stats)})
    doc["stats"]["notes"] = list(ctx.notes)
    if ctx.graph.errors:
        doc["stats"]["errors"] = list(ctx.graph.errors)
    return doc

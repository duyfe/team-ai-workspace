"""vue_sfc — Vue single-file components: the <script> block is parsed like TS/JS (symbols, imports, env reads,
HTTP calls), with line numbers kept aligned to the .vue file. Nuxt pages/ directory → GET routes (Nuxt file routing:
pages/jp/contact/index.vue → /jp/contact, _id.vue or [id].vue → {id}). Runs after ts_js so cross-file imports resolve.
"""
from __future__ import annotations

import posixpath
import re

from .. import tsq
from ..code_graph import Context
from .ts_js import analyze, link_heritage, link_imports, register_parsed


def _script_block(src: bytes) -> tuple[bytes, str] | None:
    tree = tsq.parse(src, "vue")
    for node in tree.root_node.children:
        if node.type != "script_element":
            continue
        lang = "javascript"
        for child in node.children:
            if child.type == "start_tag":
                for attr in tsq.named(child):
                    if attr.type == "attribute" and "lang" in tsq.text(attr, src) and "ts" in tsq.text(attr, src):
                        lang = "typescript"
            elif child.type == "raw_text":
                # pad with newlines so tree-sitter line numbers equal the .vue line numbers
                return b"\n" * child.start_point[0] + src[child.start_byte:child.end_byte], lang
    return None


def _nuxt_route(pages_dir: str, rel: str) -> str:
    tail = rel[len(pages_dir) + 1:]
    tail = tail[: tail.rfind(".")]
    segments = []
    for seg in tail.split("/"):
        if seg == "index":
            continue
        if seg.startswith("_") or (seg.startswith("[") and seg.endswith("]")):
            name = seg.strip("_[]")
            segments.append("{*" + name[3:] + "}" if name.startswith("...") else "{" + name + "}")
        else:
            segments.append(seg)
    return "/" + "/".join(segments)


def extract(ctx: Context) -> None:
    rels: list[str] = []
    for rel in ctx.files:
        if not rel.endswith(".vue"):
            continue
        block = _script_block(ctx.read_bytes(rel))
        ctx.stats["vue_files"] += 1
        if block is None:
            ctx.add_file(rel, lang="vue")
            continue
        script, lang = block
        pf = analyze(rel, lang, script)
        pf.lang = "vue"
        register_parsed(ctx, pf)
        rels.append(rel)
    link_imports(ctx, rels)
    link_heritage(ctx, rels)

    for root in ctx.app_roots:
        if "nuxt" not in root.dependencies:
            continue
        prefix = root.path + "/" if root.path else ""
        pages_dir = next((c for c in (prefix + "pages", prefix + "src/pages", prefix + "app/pages") if any(f.startswith(c + "/") for f in ctx.files)), None)
        if pages_dir is None:
            continue
        for rel in ctx.files:
            if not rel.startswith(pages_dir + "/") or not rel.endswith(".vue"):
                continue
            url = _nuxt_route(pages_dir, rel)
            rid = ctx.route_id("GET", url)
            ev = ctx.evidence(rel, 1)
            ctx.add_node(rid, "Route", f"GET {url}", {"method": "GET", "pattern": url, "framework": "nuxt", "kind": "page", "app_root": root.path, "file": rel}, ev)
            ctx.add_edge(ctx.file_id(rel), rid, "CONTAINS", ev)
            target = ctx.sym_id(rel, "default") if ctx.has_symbol(rel, "default") else ctx.file_id(rel)
            ctx.add_edge(rid, target, "ROUTES_TO", ev, {"handler": "default"})
            ctx.stats["routes"] += 1

"""nextjs — App Router file conventions → Route nodes; middleware.ts `config.matcher` → WRAPPED_BY.

  app/[locale]/contact/page.tsx → GET /{locale}/contact ; app/api/settings/route.ts → GET|POST /api/settings
Route groups `(x)` are dropped, `[x]` → {x}, `[...x]` → {*x}, `[[...x]]` → {*x?}. Runs per app root that
depends on `next`. Matchers that cannot be compiled produce no edges (noted), never guessed.
"""
from __future__ import annotations

import posixpath
import re

from .. import tsq
from ..code_graph import Context
from .ts_js import ParsedFile

PAGE_FILES = {"page.tsx", "page.ts", "page.jsx", "page.js"}
ROUTE_FILES = {"route.ts", "route.js"}
HTTP_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")


def _url_from(app_dir: str, rel: str) -> str:
    directory = posixpath.dirname(rel)
    tail = directory[len(app_dir):].strip("/")
    segments = []
    for seg in tail.split("/") if tail else []:
        if seg.startswith("(") and seg.endswith(")") or seg.startswith("@"):
            continue
        if seg.startswith("[[...") and seg.endswith("]]"):
            segments.append("{*" + seg[5:-2] + "?}")
        elif seg.startswith("[...") and seg.endswith("]"):
            segments.append("{*" + seg[4:-1] + "}")
        elif seg.startswith("[") and seg.endswith("]"):
            segments.append("{" + seg[1:-1] + "}")
        else:
            segments.append(seg)
    return "/" + "/".join(segments)


def _matcher_regex(matcher: str):
    if "(" in matcher:
        pattern = re.sub(r":(\w+)", r"[^/]+", matcher)
    else:
        pattern = re.escape(matcher)
        pattern = re.sub(r"\\:(\w+)\\\*", r".*", pattern)
        pattern = re.sub(r"\\:(\w+)\\\+", r".+", pattern)
        pattern = re.sub(r"\\:(\w+)", r"[^/]+", pattern)
        pattern = pattern.replace(r"\*", ".*")
    try:
        return re.compile("^" + pattern + "$")
    except re.error:
        return None


def _test_path(pattern: str) -> str:
    return re.sub(r"\{\*[^}]+\}", "a/b", re.sub(r"\{[^*}][^}]*\}", "x", pattern)) or "/"


def _middleware(ctx: Context, rel: str) -> tuple[list[str], str | None, list[str]]:
    """(matchers, middleware symbol id, unparsed matchers)."""
    pf: ParsedFile | None = ctx.parsed.get(rel)
    if pf is None:
        return [], None, []
    matchers: list[str] = []
    config = pf.locals.get("config")
    if config is not None and config.type == "object":
        for pair in config.children:
            if pair.type == "pair" and tsq.text(tsq.field(pair, "key"), pf.src) == "matcher":
                value = tsq.field(pair, "value")
                if value is None:
                    continue
                if value.type == "array":
                    for item in tsq.named(value):
                        literal = tsq.string_value(item, pf.src)
                        if literal is not None:
                            matchers.append(literal)
                else:
                    literal = tsq.string_value(value, pf.src)
                    if literal is not None:
                        matchers.append(literal)
    local = pf.exports.get("default") or pf.exports.get("middleware")
    sym = ctx.sym_id(rel, local) if local and ctx.has_symbol(rel, local) else None
    unparsed = [m for m in matchers if _matcher_regex(m) is None]
    return matchers, sym, unparsed


def extract(ctx: Context) -> None:
    for root in ctx.app_roots:
        if "next" not in root.dependencies:
            continue
        prefix = root.path + "/" if root.path else ""
        app_dir = next((c for c in (prefix + "src/app", prefix + "app") if any(f.startswith(c + "/") for f in ctx.files)), None)
        if app_dir is None:
            ctx.note(f"next app root '{root.path or '.'}' has no app/ directory (pages router?) — skipped")
            continue
        middleware_rel = next((c for c in (prefix + "src/middleware.ts", prefix + "src/middleware.js", prefix + "middleware.ts", prefix + "middleware.js")
                               if c in ctx.file_set), None)
        matchers, mw_sym, unparsed = _middleware(ctx, middleware_rel) if middleware_rel else ([], None, [])
        for bad in unparsed:
            ctx.note(f"middleware matcher not compilable, no WRAPPED_BY: {bad!r} ({middleware_rel})")
        regexes = [r for r in (_matcher_regex(m) for m in matchers) if r is not None]
        for rel in ctx.files:
            if not rel.startswith(app_dir + "/"):
                continue
            base = posixpath.basename(rel)
            pf: ParsedFile | None = ctx.parsed.get(rel)
            if base in PAGE_FILES:
                kind, methods = "page", ["GET"]
            elif base in ROUTE_FILES:
                kind = "api"
                methods = [m for m in HTTP_METHODS if pf is not None and m in pf.exports] or []
                if not methods:
                    ctx.note(f"route file without HTTP method exports: {rel}")
                    continue
            else:
                continue
            url = _url_from(app_dir, rel)
            for method in methods:
                rid = ctx.route_id(method, url)
                props = {"method": method, "pattern": url, "framework": "nextjs", "kind": kind, "app_root": root.path, "file": rel}
                ev = ctx.evidence(rel, 1)
                ctx.add_node(rid, "Route", f"{method} {url}", props, ev)
                ctx.add_edge(ctx.file_id(rel), rid, "CONTAINS", ev)
                if kind == "page":
                    local = pf.exports.get("default") if pf else None
                else:
                    local = method
                target = ctx.sym_id(rel, local) if local and ctx.has_symbol(rel, local) else ctx.file_id(rel)
                ctx.add_edge(rid, target, "ROUTES_TO", ev, {"handler": local or "default"})
                if mw_sym and any(r.match(_test_path(url)) for r in regexes):
                    ctx.add_edge(rid, mw_sym, "WRAPPED_BY", ev, {"matcher": matchers[0] if len(matchers) == 1 else "|".join(matchers)})
                ctx.stats["routes"] += 1

"""http_call — outgoing HTTP call sites → HttpCall nodes + CALLS_HTTP (KB_GRAPH_UPGRADE_PLAN.md §2.1, §3.1).

Recognised: fetch/$fetch/useFetch, axios.<m>/axios instances (axios.create), ky, $axios.$get style (Nuxt).
URL templates keep `${process.env.X}` as `{X}` (base envvar:X); other substitutions become `{param}`. A URL
that cannot be made static becomes the aggregated node "<dynamic>" — never guessed (stats.dynamic_calls).
"""
from __future__ import annotations

import re

from .. import tsq
from ..code_graph import Context
from .ts_js import FUNCTION_VALUES, ParsedFile

FETCH_NAMES = {"fetch", "$fetch", "useFetch", "ofetch", "globalThis.fetch", "window.fetch"}
HTTP_LIBS = {"axios", "ky", "$axios", "got"}
CALL_METHODS = {"get", "post", "put", "delete", "patch", "head", "options", "request",
                "$get", "$post", "$put", "$delete", "$patch"}
ENV_RE = re.compile(r"^(?:process\.env|import\.meta\.env)(?:\.(\w+)|\[['\"](\w+)['\"]\])$")
UNWRAP = {"as_expression", "satisfies_expression", "non_null_expression", "parenthesized_expression", "type_assertion"}


def _env_name(node, src: bytes) -> str | None:
    match = ENV_RE.match(tsq.text(node, src))
    return (match.group(1) or match.group(2)) if match else None


def _lib_names(pf: ParsedFile) -> set[str]:
    names = set(HTTP_LIBS)
    for imp in pf.imports:
        if imp.spec in ("axios", "ky", "got") and imp.default:
            names.add(imp.default)
    for name, value in pf.locals.items():
        if value.type == "call_expression":
            callee = tsq.field(value, "function")
            if callee is not None and tsq.text(callee, pf.src).endswith(".create"):
                names.add(name)
    return names


def _url_parts(node, pf: ParsedFile, depth: int = 0) -> list[tuple[str, str]] | None:
    """[("text", s) | ("env", NAME) | ("param", "")] or None when the expression is not URL-like."""
    src = pf.src
    if depth > 3 or node is None:
        return None
    if node.type in UNWRAP:
        inner = tsq.named(node)
        return _url_parts(inner[0], pf, depth + 1) if inner else None
    literal = tsq.string_value(node, src)
    if literal is not None:
        return [("text", literal)]
    if node.type == "template_string":
        parts: list[tuple[str, str]] = []
        for kind, value in tsq.template_parts(node, src):
            if kind == "text":
                parts.append(("text", value))
            else:
                env = _env_name(value, src)
                parts.append(("env", env) if env else ("param", ""))
        return parts
    if node.type == "binary_expression" and tsq.text(tsq.field(node, "operator") or node, src).strip() == "+":
        left = _url_parts(tsq.field(node, "left"), pf, depth + 1)
        right = _url_parts(tsq.field(node, "right"), pf, depth + 1)
        return (left or [("param", "")]) + (right or [("param", "")])
    if node.type in ("member_expression", "subscript_expression"):
        env = _env_name(node, src)
        return [("env", env)] if env else [("param", "")]
    if node.type == "identifier":
        name = tsq.text(node, src)
        value = pf.locals.get(name)
        if value is None:  # const declared inside the enclosing function (e.g. `const verifyURL = \`...\`` then fetch(verifyURL))
            scope = tsq.enclosing_top_level(node)
            for candidate in tsq.walk(scope):
                if candidate.type == "variable_declarator" and tsq.field(candidate, "name") is not None \
                        and tsq.text(tsq.field(candidate, "name"), src) == name and tsq.field(candidate, "value") is not None:
                    value = tsq.field(candidate, "value")
                    break
        return _url_parts(value, pf, depth + 1) if value is not None else None
    return None


def _normalize(parts: list[tuple[str, str]] | None) -> tuple[str, str, str, bool]:
    """→ (url_raw, url_norm, base, dynamic)."""
    if not parts or parts[0][0] == "param":
        return ("", "<dynamic>", "dynamic", True)
    raw = "".join(v if k == "text" else ("${" + v + "}" if k == "env" else "${...}") for k, v in parts)
    norm = "".join(v if k == "text" else ("{" + v + "}" if k == "env" else "{param}") for k, v in parts)
    norm = norm.split("?", 1)[0]
    if parts[0][0] == "env":
        base = f"envvar:{parts[0][1]}"
    elif re.match(r"^https?://", norm):
        base = "literal"
    elif norm.startswith("/"):
        base = "relative"
    else:
        return (raw, "<dynamic>", "dynamic", True)
    return (raw, norm, base, False)


def _method_from_options(options, pf: ParsedFile) -> str | None:
    if options is None or options.type != "object":
        return None
    for pair in options.children:
        if pair.type == "pair" and tsq.text(tsq.field(pair, "key"), pf.src).strip("'\"") == "method":
            literal = tsq.string_value(tsq.field(pair, "value"), pf.src) if tsq.field(pair, "value") is not None else None
            return literal.upper() if literal else None
    return None


def _enclosing_symbol(ctx: Context, pf: ParsedFile, node) -> str:
    top = tsq.enclosing_top_level(node)
    candidate = top
    if top.type == "export_statement" and tsq.field(top, "declaration") is not None:
        candidate = tsq.field(top, "declaration")
    name = None
    if candidate.type in ("function_declaration", "class_declaration", "abstract_class_declaration", "generator_function_declaration"):
        name_node = tsq.field(candidate, "name")
        name = tsq.text(name_node, pf.src) if name_node is not None else None
    elif candidate.type in ("lexical_declaration", "variable_declaration"):
        for declarator in candidate.children:
            if declarator.type == "variable_declarator" and tsq.field(declarator, "name") is not None:
                name = tsq.text(tsq.field(declarator, "name"), pf.src)
                break
    elif top.type == "export_statement" and "default" in [c.type for c in top.children]:
        name = pf.exports.get("default")
    if name and ctx.has_symbol(pf.rel, name):
        return ctx.sym_id(pf.rel, name)
    return ctx.file_id(pf.rel)


def extract(ctx: Context) -> None:
    for rel in ctx.files:
        pf: ParsedFile | None = ctx.parsed.get(rel)
        if pf is None:
            continue
        libs = _lib_names(pf)
        for node in tsq.walk(pf.root):
            if node.type != "call_expression":
                continue
            callee = tsq.field(node, "function")
            args_node = tsq.field(node, "arguments")
            if callee is None or args_node is None:
                continue
            args = tsq.named(args_node)
            callee_text = tsq.text(callee, pf.src)
            method: str | None = None
            url_node = None
            if callee_text in FETCH_NAMES:
                if not args:
                    continue
                url_node = args[0]
                method = _method_from_options(args[1] if len(args) > 1 else None, pf) or "GET"
            elif callee.type == "member_expression":
                obj, prop = tsq.field(callee, "object"), tsq.field(callee, "property")
                if obj is None or prop is None:
                    continue
                obj_text = tsq.text(obj, pf.src)
                prop_text = tsq.text(prop, pf.src)
                if prop_text not in CALL_METHODS or not (obj_text in libs or obj_text.split(".")[-1] in libs):
                    continue
                if not args:
                    continue
                if prop_text == "request":
                    options = args[0]
                    url_node = next((tsq.field(p, "value") for p in options.children if p.type == "pair" and tsq.text(tsq.field(p, "key"), pf.src).strip("'\"") == "url"), None) if options.type == "object" else None
                    method = _method_from_options(options, pf) or "GET"
                else:
                    url_node = args[0]
                    method = prop_text.lstrip("$").upper()
            elif callee.type == "identifier" and callee_text in libs and args and args[0].type == "object":
                options = args[0]
                url_node = next((tsq.field(p, "value") for p in options.children if p.type == "pair" and tsq.text(tsq.field(p, "key"), pf.src).strip("'\"") == "url"), None)
                method = _method_from_options(options, pf) or "GET"
            else:
                continue
            if url_node is None:
                continue
            raw, norm, base, dynamic = _normalize(_url_parts(url_node, pf))
            if base == "relative" and callee.type == "member_expression" and "$axios" in callee_text:
                base = "runtime-config:axios.baseURL"  # Nuxt axios module prefixes baseURL — target resolved at merge, not to own pages
            line = tsq.line(node)
            hid = ctx.http_id(method, norm)
            props = {"method": method, "url_norm": norm, "base": base, "sites": [f"{rel}:{line}"], "count": 1}
            if raw:
                props["url_raw"] = tsq.collapse(raw, 200)
            existing = ctx.graph.nodes.get(hid)
            if existing is not None:
                existing.props["count"] = existing.props.get("count", 1) + 1
                if f"{rel}:{line}" not in existing.props["sites"]:
                    existing.props["sites"].append(f"{rel}:{line}")
            else:
                ctx.add_node(hid, "HttpCall", f"{method} {norm}", props, ctx.evidence(rel, line))
            ctx.add_edge(_enclosing_symbol(ctx, pf, node), hid, "CALLS_HTTP", ctx.evidence(rel, line), {"loc": f"{rel}:{line}"})
            ctx.stats["http_calls"] += 1
            if dynamic:
                ctx.stats["dynamic_calls"] += 1

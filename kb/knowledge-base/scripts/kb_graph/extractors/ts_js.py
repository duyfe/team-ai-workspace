"""ts_js — TypeScript/JavaScript files → CodeFile, Symbol (class | function | const-export), IMPORTS,
EXTENDS/IMPLEMENTS. File-level import resolution, no type-checking (spec §3.2).

Symbols: every top-level function/class declaration, every exported top-level declaration, and top-level
consts initialised with a function/arrow (handlers). Types/interfaces are skipped. Bodies are never stored.
"""
from __future__ import annotations

import posixpath
from dataclasses import dataclass, field

from .. import tsq
from ..code_graph import Context

FUNCTION_TYPES = {"function_declaration", "generator_function_declaration"}
CLASS_TYPES = {"class_declaration", "abstract_class_declaration"}
FUNCTION_VALUES = {"arrow_function", "function_expression", "function", "generator_function"}
VAR_DECLS = {"lexical_declaration", "variable_declaration"}


@dataclass
class ImportInfo:
    spec: str
    line: int
    default: str | None = None
    namespace: str | None = None
    named: dict[str, str] = field(default_factory=dict)  # local name → imported name
    resolved: tuple[str, str] = ("unresolved", "")


@dataclass
class SymbolInfo:
    name: str
    kind: str
    line: int
    node: object
    exported: bool
    value: object | None = None
    heritage: list[tuple[str, str]] = field(default_factory=list)  # ("extends"|"implements", name)


@dataclass
class ParsedFile:
    rel: str
    lang: str
    src: bytes
    tree: object
    symbols: dict[str, SymbolInfo] = field(default_factory=dict)
    exports: dict[str, str] = field(default_factory=dict)  # exported name → local name
    re_exports: dict[str, tuple[str, str]] = field(default_factory=dict)  # exported → (spec, imported name)
    imports: list[ImportInfo] = field(default_factory=list)
    locals: dict[str, object] = field(default_factory=dict)  # top-level const name → value node

    @property
    def root(self):
        return self.tree.root_node

    def binding(self, name: str):
        """("symbol", SymbolInfo) | ("import", ImportInfo, imported) | ("local", value_node) | None."""
        if name in self.symbols:
            return ("symbol", self.symbols[name])
        for imp in self.imports:
            if imp.default == name:
                return ("import", imp, "default")
            if imp.namespace == name:
                return ("import", imp, "*")
            if name in imp.named:
                return ("import", imp, imp.named[name])
        if name in self.locals:
            return ("local", self.locals[name])
        return None


def _signature(node, src: bytes) -> str:
    target = node  # climb declarator → declaration → export statement so the signature reads like the source line
    while target.parent is not None and target.parent.type in ("lexical_declaration", "variable_declaration", "export_statement"):
        target = target.parent
    raw = tsq.text(target, src)
    cut = len(raw)
    for marker in ("{", "=>", ";"):
        pos = raw.find(marker)
        if pos != -1:
            cut = min(cut, pos)
    return tsq.collapse(raw[:cut].rstrip(" =") or raw.split("\n")[0])


def _declarations(node, src: bytes, exported: bool) -> list[SymbolInfo]:
    out: list[SymbolInfo] = []
    if node.type in FUNCTION_TYPES:
        name = tsq.field(node, "name")
        out.append(SymbolInfo(tsq.text(name, src) if name else "default", "function", tsq.line(node), node, exported))
    elif node.type in CLASS_TYPES:
        name = tsq.field(node, "name")
        info = SymbolInfo(tsq.text(name, src) if name else "default", "class", tsq.line(node), node, exported)
        for child in node.children:
            if child.type != "class_heritage":
                continue
            for clause in child.children:
                if clause.type == "extends_clause":
                    for value in tsq.named(clause):
                        if value.type in ("identifier", "member_expression"):
                            info.heritage.append(("extends", tsq.text(value, src)))
                elif clause.type == "implements_clause":
                    for value in tsq.named(clause):
                        info.heritage.append(("implements", tsq.text(value, src).split("<")[0]))
        out.append(info)
    elif node.type in VAR_DECLS:
        for declarator in node.children:
            if declarator.type != "variable_declarator":
                continue
            name = tsq.field(declarator, "name")
            value = tsq.field(declarator, "value")
            if name is None or name.type != "identifier":
                continue
            is_function = value is not None and value.type in FUNCTION_VALUES
            if exported or is_function:
                kind = "function" if is_function else "const-export"
                out.append(SymbolInfo(tsq.text(name, src), kind, tsq.line(declarator), declarator, exported, value))
    return out


def analyze(rel: str, lang: str, src: bytes) -> ParsedFile:
    tree = tsq.parse(src, lang)
    pf = ParsedFile(rel=rel, lang=lang, src=src, tree=tree)
    for node in tree.root_node.children:
        if node.type == "import_statement":
            _import(pf, node)
        elif node.type == "export_statement":
            _export(pf, node)
        elif node.type in FUNCTION_TYPES or node.type in CLASS_TYPES or node.type in VAR_DECLS:
            for sym in _declarations(node, src, exported=False):
                pf.symbols.setdefault(sym.name, sym)
            if node.type in VAR_DECLS:
                for declarator in node.children:
                    if declarator.type == "variable_declarator":
                        name, value = tsq.field(declarator, "name"), tsq.field(declarator, "value")
                        if name is not None and name.type == "identifier" and value is not None:
                            pf.locals.setdefault(tsq.text(name, src), value)
                            _require(pf, tsq.text(name, src), value, tsq.line(declarator))
        elif node.type == "expression_statement":
            _cjs_export(pf, node)
    return pf


def _import(pf: ParsedFile, node) -> None:
    source = tsq.field(node, "source")
    if source is None:
        return
    spec = tsq.string_value(source, pf.src) or ""
    info = ImportInfo(spec=spec, line=tsq.line(node))
    for clause in node.children:
        if clause.type != "import_clause":
            continue
        for child in clause.children:
            if child.type == "identifier":
                info.default = tsq.text(child, pf.src)
            elif child.type == "namespace_import":
                idents = [c for c in tsq.named(child) if c.type == "identifier"]
                if idents:
                    info.namespace = tsq.text(idents[-1], pf.src)
            elif child.type == "named_imports":
                for spec_node in child.children:
                    if spec_node.type != "import_specifier":
                        continue
                    name = tsq.field(spec_node, "name")
                    alias = tsq.field(spec_node, "alias")
                    if name is not None:
                        imported = tsq.text(name, pf.src)
                        info.named[tsq.text(alias, pf.src) if alias is not None else imported] = imported
    pf.imports.append(info)


def _require(pf: ParsedFile, local: str, value, line: int) -> None:
    """const x = require('y') — CommonJS import."""
    if value.type != "call_expression":
        return
    callee = tsq.field(value, "function")
    args = tsq.named(tsq.field(value, "arguments")) if tsq.field(value, "arguments") is not None else []
    if callee is not None and tsq.text(callee, pf.src) == "require" and args and args[0].type == "string":
        pf.imports.append(ImportInfo(spec=tsq.string_value(args[0], pf.src) or "", line=line, default=local))


def _export(pf: ParsedFile, node) -> None:
    src = pf.src
    is_default = any(c.type == "default" for c in node.children)
    declaration = tsq.field(node, "declaration")
    source = tsq.field(node, "source")
    if declaration is not None:
        for sym in _declarations(declaration, src, exported=True):
            if is_default and sym.name == "default":
                pass
            pf.symbols.setdefault(sym.name, sym)
            pf.exports[sym.name] = sym.name
            if is_default:
                pf.exports["default"] = sym.name
            if sym.value is not None:
                pf.locals.setdefault(sym.name, sym.value)
        return
    if source is not None:  # re-exports
        spec = tsq.string_value(source, src) or ""
        for child in node.children:
            if child.type == "export_clause":
                for spec_node in child.children:
                    if spec_node.type == "export_specifier":
                        name, alias = tsq.field(spec_node, "name"), tsq.field(spec_node, "alias")
                        if name is not None:
                            imported = tsq.text(name, src)
                            pf.re_exports[tsq.text(alias, src) if alias is not None else imported] = (spec, imported)
            elif child.type == "namespace_export":
                idents = [c for c in tsq.named(child) if c.type == "identifier"]
                if idents:
                    pf.re_exports[tsq.text(idents[-1], src)] = (spec, "*")
        if not any(c.type in ("export_clause", "namespace_export") for c in node.children):
            pf.re_exports.setdefault("*", (spec, "*"))
        return
    for child in node.children:
        if child.type == "export_clause":
            for spec_node in child.children:
                if spec_node.type == "export_specifier":
                    name, alias = tsq.field(spec_node, "name"), tsq.field(spec_node, "alias")
                    if name is not None:
                        local = tsq.text(name, src)
                        pf.exports[tsq.text(alias, src) if alias is not None else local] = local
            return
    value = tsq.field(node, "value")
    if value is None:
        candidates = [c for c in tsq.named(node) if c.type not in ("comment",)]
        value = candidates[-1] if candidates else None
    if is_default and value is not None:
        if value.type == "identifier":
            pf.exports["default"] = tsq.text(value, src)
        else:
            kind = "function" if value.type in FUNCTION_VALUES else ("class" if value.type == "class" else "const-export")
            pf.symbols.setdefault("default", SymbolInfo("default", kind, tsq.line(node), node, True, value))
            pf.exports["default"] = "default"


def _cjs_export(pf: ParsedFile, node) -> None:
    expr = tsq.named(node)[0] if tsq.named(node) else None
    if expr is None or expr.type != "assignment_expression":
        return
    left = tsq.text(tsq.field(expr, "left"), pf.src)
    right = tsq.field(expr, "right")
    if left == "module.exports" and right is not None:
        if right.type == "identifier":
            pf.exports["default"] = tsq.text(right, pf.src)
        elif right.type == "object":
            for pair in right.children:
                if pair.type == "shorthand_property_identifier":
                    pf.exports[tsq.text(pair, pf.src)] = tsq.text(pair, pf.src)
                elif pair.type == "pair" and tsq.field(pair, "value") is not None and tsq.field(pair, "value").type == "identifier":
                    pf.exports[tsq.text(tsq.field(pair, "key"), pf.src)] = tsq.text(tsq.field(pair, "value"), pf.src)
    elif left.startswith(("module.exports.", "exports.")) and right is not None:
        name = left.rsplit(".", 1)[1]
        if right.type == "identifier":
            pf.exports[name] = tsq.text(right, pf.src)
        else:
            pf.symbols.setdefault(name, SymbolInfo(name, "function" if right.type in FUNCTION_VALUES else "const-export",
                                                   tsq.line(node), node, True, right))
            pf.exports[name] = name


def resolve_symbol(ctx: Context, pf: ParsedFile, name: str, depth: int = 0) -> str | None:
    """Local name (possibly `obj.prop` or `fn(...)`) → Symbol id in this or an imported file, or None."""
    if depth > 4 or not name:
        return None
    base = name.split(".")[0].split("(")[0].strip()
    bound = pf.binding(base)
    if bound is None:
        return None
    if bound[0] == "symbol":
        return ctx.sym_id(pf.rel, bound[1].name) if ctx.has_symbol(pf.rel, bound[1].name) else None
    if bound[0] == "import":
        imp, imported = bound[1], bound[2]
        kind, target = imp.resolved
        if kind != "file" or target not in ctx.parsed or imported == "*":
            return None
        tpf: ParsedFile = ctx.parsed[target]
        local = tpf.exports.get(imported)
        if local and ctx.has_symbol(target, local):
            return ctx.sym_id(target, local)
        if imported in tpf.re_exports:
            spec, inner = tpf.re_exports[imported]
            kind2, target2 = ctx.resolver.resolve(target, spec)
            if kind2 == "file" and target2 in ctx.parsed:
                tpf2 = ctx.parsed[target2]
                local2 = tpf2.exports.get(inner)
                if local2 and ctx.has_symbol(target2, local2):
                    return ctx.sym_id(target2, local2)
        return None
    return None


def register_parsed(ctx: Context, pf: ParsedFile) -> None:
    """CodeFile + Symbol nodes for one parsed file (used by ts_js and vue_sfc)."""
    ctx.parsed[pf.rel] = pf
    ctx.add_file(pf.rel, lang=pf.lang, loc=pf.src.count(b"\n") + 1)
    for sym in pf.symbols.values():
        extra = {"heritage": [f"{k}:{n}" for k, n in sym.heritage]} if sym.heritage else None
        ctx.add_symbol(pf.rel, sym.name, sym.kind, sym.line, _signature(sym.node, pf.src), sym.exported, extra)
    ctx.stats["symbols"] += len(pf.symbols)


def link_imports(ctx: Context, rels: list[str]) -> None:
    for rel in rels:
        pf = ctx.parsed.get(rel)
        if pf is None:
            continue
        for imp in pf.imports:
            imp.resolved = ctx.resolver.resolve(rel, imp.spec)
            kind, target = imp.resolved
            names = sorted(set(imp.named.values()) | ({"default"} if imp.default else set()) | ({"*"} if imp.namespace else set()))
            if kind == "file":
                ctx.add_file(target)
                ctx.add_edge(ctx.file_id(rel), ctx.file_id(target), "IMPORTS", ctx.evidence(rel, imp.line), {"names": names})
            elif kind == "pkg":
                ctx.add_node(f"pkg:{target}", "Package", target, {}, ctx.evidence(rel, imp.line))
                ctx.add_edge(ctx.file_id(rel), f"pkg:{target}", "IMPORTS", ctx.evidence(rel, imp.line), {"names": names})
            else:
                ctx.stats["unresolved_imports"] += 1
                ctx.note(f"unresolved import '{imp.spec}' in {rel}:{imp.line}")


def link_heritage(ctx: Context, rels: list[str]) -> None:
    for rel in rels:
        pf = ctx.parsed.get(rel)
        if pf is None:
            continue
        for sym in pf.symbols.values():
            for relation, name in sym.heritage:
                target = resolve_symbol(ctx, pf, name)
                if target:
                    ctx.add_edge(ctx.sym_id(rel, sym.name), target, relation.upper(), ctx.evidence(rel, sym.line))


def extract(ctx: Context) -> None:
    rels: list[str] = []
    for rel in ctx.files:
        ext = posixpath.splitext(rel)[1]
        lang = tsq.LANG_BY_EXT.get(ext)
        if lang is None:
            continue
        if rel.endswith(".d.ts"):
            ctx.stats["skipped_dts"] += 1
            continue
        register_parsed(ctx, analyze(rel, lang, ctx.read_bytes(rel)))
        rels.append(rel)
    link_imports(ctx, rels)
    link_heritage(ctx, rels)

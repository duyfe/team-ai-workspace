"""express — Route nodes from Express apps/routers, with mount-prefix composition (spec §3.2, 2026-09-22).

  router.use('/api/jp/contact', contactRoutes)  +  router.post('/', a, b, handler)  →  POST /api/jp/contact
Only string-literal paths; dynamic paths are counted in stats.skipped_dynamic. Router-level middleware
(`router.use(fn)`) wraps every route of that router. Handlers/middlewares resolve to Symbol nodes when the
identifier is a local or imported declaration; otherwise the Route points at the file.
"""
from __future__ import annotations

import posixpath
from dataclasses import dataclass, field

from .. import tsq
from ..code_graph import Context
from .ts_js import ParsedFile, resolve_symbol

METHODS = {"get", "post", "put", "delete", "patch", "options", "head", "all"}
MAX_DEPTH = 10


@dataclass
class RouteDecl:
    method: str
    path: str
    handlers: list[str]
    line: int


@dataclass
class RouterDef:
    rel: str
    var: str
    kind: str  # app | router
    routes: list[RouteDecl] = field(default_factory=list)
    mounts: list[tuple[str, str, int]] = field(default_factory=list)  # (prefix, binding text, line)
    middlewares: list[str] = field(default_factory=list)  # router-level, applies to every route


def _express_bindings(pf: ParsedFile) -> tuple[set[str], set[str]]:
    """(names bound to the express default export, names bound to Router)."""
    express_names: set[str] = set()
    router_names: set[str] = set()
    for imp in pf.imports:
        if imp.spec != "express":
            continue
        if imp.default:
            express_names.add(imp.default)
        if imp.namespace:
            express_names.add(imp.namespace)
        for local, imported in imp.named.items():
            if imported == "Router":
                router_names.add(local)
            elif imported == "default":
                express_names.add(local)
    return express_names, router_names


def _router_vars(pf: ParsedFile, express_names: set[str], router_names: set[str]) -> dict[str, str]:
    factories_app = express_names
    factories_router = router_names | {f"{e}.Router" for e in express_names}
    result: dict[str, str] = {}
    for node in tsq.walk(pf.root):
        if node.type != "variable_declarator":
            continue
        name, value = tsq.field(node, "name"), tsq.field(node, "value")
        if name is None or value is None or name.type != "identifier" or value.type != "call_expression":
            continue
        callee = tsq.field(value, "function")
        callee_text = tsq.text(callee, pf.src) if callee is not None else ""
        if callee_text in factories_app:
            result[tsq.text(name, pf.src)] = "app"
        elif callee_text in factories_router:
            result[tsq.text(name, pf.src)] = "router"
    return result


def _arg_name(node, src: bytes) -> str:
    if node.type == "call_expression":
        callee = tsq.field(node, "function")
        return tsq.collapse(tsq.text(callee, src), 80) + "()" if callee is not None else "<call>"
    if node.type in ("arrow_function", "function_expression", "function"):
        return "<inline>"
    if node.type == "spread_element":
        return "..." + tsq.collapse(tsq.text(node, src)[3:], 60)
    return tsq.collapse(tsq.text(node, src), 80)


def _collect(pf: ParsedFile, router_vars: dict[str, str], ctx: Context) -> dict[str, RouterDef]:
    defs = {var: RouterDef(pf.rel, var, kind) for var, kind in router_vars.items()}
    for node in tsq.walk(pf.root):
        if node.type != "call_expression":
            continue
        callee = tsq.field(node, "function")
        if callee is None or callee.type != "member_expression":
            continue
        obj, prop = tsq.field(callee, "object"), tsq.field(callee, "property")
        if obj is None or prop is None or obj.type != "identifier" or tsq.text(obj, pf.src) not in defs:
            continue
        method = tsq.text(prop, pf.src)
        rdef = defs[tsq.text(obj, pf.src)]
        args_node = tsq.field(node, "arguments")
        args = tsq.named(args_node) if args_node is not None else []
        if method in METHODS:
            if len(args) < 2:
                continue  # `app.get('setting')` is the settings getter, not a route; a route needs path + handler
            path = tsq.string_value(args[0], pf.src)
            if path is None:
                ctx.stats["skipped_dynamic"] += 1
                ctx.note(f"dynamic route path skipped in {pf.rel}:{tsq.line(node)}")
                continue
            handlers = [_arg_name(a, pf.src) for a in args[1:]]
            rdef.routes.append(RouteDecl(method.upper(), path, handlers, tsq.line(node)))
        elif method == "use":
            if not args:
                continue
            first_path = tsq.string_value(args[0], pf.src)
            if first_path is not None:
                for arg in args[1:]:
                    if arg.type in ("identifier", "member_expression"):
                        rdef.mounts.append((first_path, tsq.text(arg, pf.src), tsq.line(node)))
                    else:
                        rdef.middlewares.append(f"{first_path} {_arg_name(arg, pf.src)}")
            else:
                for arg in args:
                    if arg.type == "identifier":
                        rdef.mounts.append(("", tsq.text(arg, pf.src), tsq.line(node)))  # router or middleware — decided at resolution
                    else:
                        rdef.middlewares.append(_arg_name(arg, pf.src))
    return defs


def _join(prefix: str, path: str) -> str:
    full = (prefix.rstrip("/") + "/" + path.lstrip("/")).replace("//", "/")
    if len(full) > 1 and full.endswith("/"):
        full = full[:-1]
    return full or "/"


def extract(ctx: Context) -> None:
    all_defs: dict[tuple[str, str], RouterDef] = {}
    for rel in ctx.files:
        pf = ctx.parsed.get(rel)
        if pf is None:
            continue
        express_names, router_names = _express_bindings(pf)
        if not express_names and not router_names:
            continue
        router_vars = _router_vars(pf, express_names, router_names)
        if not router_vars:
            continue
        for var, rdef in _collect(pf, router_vars, ctx).items():
            all_defs[(rel, var)] = rdef

    def resolve_router(pf: ParsedFile, binding: str) -> RouterDef | None:
        if (pf.rel, binding) in all_defs:
            return all_defs[(pf.rel, binding)]
        bound = pf.binding(binding)
        if bound and bound[0] == "import":
            imp, imported = bound[1], bound[2]
            kind, target = imp.resolved
            if kind == "file" and target in ctx.parsed:
                tpf: ParsedFile = ctx.parsed[target]
                local = tpf.exports.get(imported)
                if local and (target, local) in all_defs:
                    return all_defs[(target, local)]
        return None

    mounted: set[tuple[str, str]] = set()
    emitted: set[str] = set()

    def emit(rdef: RouterDef, prefix: str, chain: list[str], inherited: list[tuple[str, str | None]], depth: int) -> None:
        """inherited: router-level middleware of the ancestors as (name, resolved symbol id | None)."""
        if depth > MAX_DEPTH:
            ctx.note(f"mount depth exceeded at {rdef.rel}:{rdef.var}")
            return
        pf: ParsedFile = ctx.parsed[rdef.rel]
        level = list(inherited)
        pending_mounts: list[tuple[str, RouterDef]] = []
        for pre, binding, line in rdef.mounts:
            sub = resolve_router(pf, binding)
            if sub is not None:
                pending_mounts.append((pre, sub))
            elif pre == "":
                level.append((binding, resolve_symbol(ctx, pf, binding)))  # `router.use(fn)` — middleware, not a router
            else:
                ctx.stats["unresolved_mounts"] += 1
                ctx.note(f"mount '{pre}' → '{binding}' not resolved in {rdef.rel}:{line}")
        level += [(name, resolve_symbol(ctx, pf, name)) for name in rdef.middlewares]
        for route in rdef.routes:
            full = _join(prefix, route.path)
            rid = ctx.route_id(route.method, full)
            per_route = [(name, resolve_symbol(ctx, pf, name)) for name in route.handlers[:-1]]
            middlewares = [name for name, _ in level + per_route]
            handler = route.handlers[-1] if route.handlers else None
            props = {"method": route.method, "pattern": full, "framework": "express", "file": rdef.rel, "line": route.line,
                     "router": rdef.var, "mount_chain": chain, "middlewares": middlewares}
            if handler:
                props["handler"] = handler
            if rid in emitted:
                ctx.stats["duplicate_routes"] += 1
            emitted.add(rid)
            ev = ctx.evidence(rdef.rel, route.line)
            ctx.add_node(rid, "Route", f"{route.method} {full}", props, ev)
            ctx.add_edge(ctx.file_id(rdef.rel), rid, "CONTAINS", ev)
            target = resolve_symbol(ctx, pf, handler) if handler else None
            ctx.add_edge(rid, target or ctx.file_id(rdef.rel), "ROUTES_TO", ev, {"handler": handler or "<inline>"})
            for name, sym in level + per_route:
                if sym:
                    ctx.add_edge(rid, sym, "WRAPPED_BY", ev, {"middleware": name})
            ctx.stats["routes"] += 1
        for pre, sub in pending_mounts:
            mounted.add((sub.rel, sub.var))
            emit(sub, _join(prefix, pre) if pre else prefix, chain + [pre] if pre and pre != "/" else chain, level, depth + 1)

    roots = [d for d in all_defs.values() if d.kind == "app"]
    for rdef in sorted(roots, key=lambda d: (d.rel, d.var)):
        emit(rdef, "", [], [], 0)
    for key in sorted(all_defs):
        rdef = all_defs[key]
        if rdef.kind == "router" and key not in mounted:
            ctx.stats["unmounted_routers"] += 1
            ctx.note(f"router '{rdef.var}' in {rdef.rel} is never mounted — routes emitted with mount '<unmounted>'")
            emit(rdef, "", ["<unmounted>"], [], 0)

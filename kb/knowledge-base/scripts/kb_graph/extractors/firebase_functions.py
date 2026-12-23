"""firebase_functions — Cloud Functions entry points (spec §3.2):
  functions.http('contact', app)                → Route ALL /contact (functions-framework) → handler symbol
  export const x = functions.https.onRequest(h) → Route ALL /x (firebase https); onCall → Route CALL x
  export const x = functions.pubsub.schedule(..)/onSchedule → Symbol props.trigger = schedule
Each such file gets an ENTRYPOINT edge from its app root.
"""
from __future__ import annotations

from .. import tsq
from ..code_graph import Context
from .ts_js import ParsedFile, resolve_symbol

MARKERS = ("firebase-functions", "@google-cloud/functions-framework")


def extract(ctx: Context) -> None:
    for rel in ctx.files:
        pf: ParsedFile | None = ctx.parsed.get(rel)
        if pf is None or not any(imp.spec.startswith(MARKERS) for imp in pf.imports):
            continue
        entry = False
        for node in tsq.walk(pf.root):
            if node.type != "call_expression":
                continue
            callee = tsq.field(node, "function")
            args_node = tsq.field(node, "arguments")
            if callee is None or args_node is None:
                continue
            callee_text = tsq.text(callee, pf.src)
            args = tsq.named(args_node)
            if callee_text.endswith(".http") and len(args) >= 2 and tsq.string_value(args[0], pf.src) is not None:
                name = tsq.string_value(args[0], pf.src)
                handler = tsq.text(args[1], pf.src)
                rid = ctx.route_id("ALL", f"/{name}")
                ev = ctx.evidence(rel, tsq.line(node))
                ctx.add_node(rid, "Route", f"ALL /{name}", {"method": "ALL", "pattern": f"/{name}", "framework": "functions-framework", "kind": "function", "file": rel, "line": tsq.line(node), "handler": handler}, ev)
                ctx.add_edge(ctx.file_id(rel), rid, "CONTAINS", ev)
                ctx.add_edge(rid, resolve_symbol(ctx, pf, handler) or ctx.file_id(rel), "ROUTES_TO", ev, {"handler": handler})
                ctx.stats["routes"] += 1
                entry = True
        for name, sym in pf.symbols.items():
            value = sym.value
            if value is None or value.type != "call_expression" or not sym.exported:
                continue
            text = tsq.text(tsq.field(value, "function") or value, pf.src)
            ev = ctx.evidence(rel, sym.line)
            if "onRequest" in text or "onCall" in text:
                method = "CALL" if "onCall" in text else "ALL"
                args = tsq.named(tsq.field(value, "arguments")) if tsq.field(value, "arguments") is not None else []
                handler = tsq.text(args[-1], pf.src) if args and args[-1].type in ("identifier", "member_expression") else None
                rid = ctx.route_id(method, f"/{name}")
                ctx.add_node(rid, "Route", f"{method} /{name}", {"method": method, "pattern": f"/{name}", "framework": "firebase-functions", "kind": "function", "file": rel, "line": sym.line, "handler": handler or name}, ev)
                ctx.add_edge(ctx.file_id(rel), rid, "CONTAINS", ev)
                target = (resolve_symbol(ctx, pf, handler) if handler else None) or ctx.sym_id(rel, name)
                ctx.add_edge(rid, target, "ROUTES_TO", ev, {"handler": handler or name})
                ctx.stats["routes"] += 1
                entry = True
            elif "schedule" in text or "pubsub" in text or "onSchedule" in text or "firestore" in text or "storage" in text:
                node = ctx.graph.nodes.get(ctx.sym_id(rel, name))
                if node is not None:
                    node.props["trigger"] = tsq.collapse(text, 80)
                entry = True
        if entry:
            root = ctx.app_root_of(rel)
            ctx.add_edge(ctx.dir_id(root.path if root else ""), ctx.file_id(rel), "ENTRYPOINT", ctx.evidence(rel, 1), {"source": "functions"})

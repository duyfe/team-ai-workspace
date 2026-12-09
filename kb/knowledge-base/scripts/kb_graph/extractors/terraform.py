"""terraform — *.tf via tree-sitter hcl: each resource/module block → Symbol (kind resource|module) with the
scalar attributes that matter for matching (project, secret_id, name, location, source); `var.X` is resolved to the
variable default declared in the same directory. tfstate is never read (spec §3.2).
"""
from __future__ import annotations

import posixpath

from .. import tsq
from ..code_graph import Context

WANTED_ATTRS = {"project", "project_id", "secret_id", "name", "location", "region", "source", "service", "account_id", "repository_id"}


def _literal(node, src: bytes) -> str | None:
    text = tsq.text(node, src).strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"' and "${" not in text:
        return text[1:-1]
    return None


def _blocks(body, src: bytes):
    for child in body.children:
        if child.type == "block":
            yield child


def _attributes(block, src: bytes) -> dict[str, str]:
    out: dict[str, str] = {}
    body = next((c for c in block.children if c.type == "body"), None)
    if body is None:
        return out
    for child in body.children:
        if child.type != "attribute":
            continue
        ident = next((c for c in child.children if c.type == "identifier"), None)
        expr = next((c for c in child.children if c.type == "expression"), None)
        if ident is None or expr is None:
            continue
        out[tsq.text(ident, src)] = tsq.text(expr, src).strip()
    return out


def extract(ctx: Context) -> None:
    variables: dict[str, dict[str, str]] = {}  # dir → var name → default literal
    parsed: list[tuple[str, object, bytes]] = []
    for rel in ctx.files:
        if not rel.endswith(".tf"):
            continue
        src = ctx.read_bytes(rel)
        tree = tsq.parse(src, "hcl")
        parsed.append((rel, tree, src))
        ctx.add_file(rel, lang="tf", loc=src.count(b"\n") + 1)
        body = next((c for c in tree.root_node.children if c.type == "body"), tree.root_node)
        for block in _blocks(body, src):
            labels = [c for c in block.children if c.type in ("identifier", "string_lit")]
            if not labels or tsq.text(labels[0], src) != "variable" or len(labels) < 2:
                continue
            name = _literal(labels[1], src) or tsq.text(labels[1], src).strip('"')
            default = _attributes(block, src).get("default")
            literal = default.strip('"') if default and default.startswith('"') and default.endswith('"') else None
            if literal is not None:
                variables.setdefault(posixpath.dirname(rel), {})[name] = literal

    def resolve(value: str, directory: str) -> str:
        if value.startswith('"') and value.endswith('"') and "${" not in value:
            return value[1:-1]
        if value.startswith("var."):
            return variables.get(directory, {}).get(value[4:], value)
        return value

    for rel, tree, src in parsed:
        directory = posixpath.dirname(rel)
        body = next((c for c in tree.root_node.children if c.type == "body"), tree.root_node)
        for block in _blocks(body, src):
            labels = [c for c in block.children if c.type in ("identifier", "string_lit")]
            if not labels:
                continue
            kind = tsq.text(labels[0], src)
            if kind not in ("resource", "module"):
                continue
            names = [(_literal(l, src) or tsq.text(l, src).strip('"')) for l in labels[1:]]
            if kind == "resource" and len(names) >= 2:
                rtype, rname = names[0], names[1]
                sym_name = f"{rtype}.{rname}"
            elif kind == "module" and names:
                rtype, rname = "module", names[0]
                sym_name = f"module.{rname}"
            else:
                continue
            attrs = {k: resolve(v, directory) for k, v in _attributes(block, src).items() if k in WANTED_ATTRS}
            extra = {"resource_type": rtype, "resource_name": rname, "attrs": attrs, "tf_dir": directory}
            ctx.add_symbol(rel, sym_name, "resource" if kind == "resource" else "module", tsq.line(block),
                           tsq.collapse(f"{kind} \"{rtype}\" \"{rname}\"" if kind == "resource" else f"module \"{rname}\""), True, extra)
            ctx.stats["tf_resources" if kind == "resource" else "tf_modules"] += 1

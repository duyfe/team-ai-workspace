"""python — stdlib `ast`: top-level functions/classes → Symbol, imports → IMPORTS (relative and repo-local
absolute modules resolve to files, everything else → pkg:<name>), class bases in the same file → EXTENDS.
"""
from __future__ import annotations

import ast
import posixpath

from ..code_graph import Context


def _module_to_file(ctx: Context, rel: str, module: str, level: int) -> str | None:
    if level:
        base = rel
        for _ in range(level):
            base = posixpath.dirname(base)
        parts = [base] if base else []
    else:
        parts = []
    candidates = []
    for start in ([posixpath.join(*parts)] if parts else [""]) + ([posixpath.dirname(rel)] if not level else []) + [""]:
        path = posixpath.join(start, *module.split(".")) if module else start
        candidates += [path + ".py", posixpath.join(path, "__init__.py")]
    for candidate in candidates:
        candidate = posixpath.normpath(candidate)
        if candidate in ctx.file_set:
            return candidate
    return None


def extract(ctx: Context) -> None:
    for rel in ctx.files:
        if not rel.endswith(".py"):
            continue
        src = ctx.read(rel)
        try:
            tree = ast.parse(src)
        except SyntaxError:
            ctx.stats["python_syntax_errors"] += 1
            ctx.add_file(rel, lang="python")
            continue
        ctx.add_file(rel, lang="python", loc=src.count("\n") + 1)
        lines = src.splitlines()
        local_classes: dict[str, str] = {}
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                sig = lines[node.lineno - 1].strip() if node.lineno - 1 < len(lines) else node.name
                ctx.add_symbol(rel, node.name, "function", node.lineno, sig[:120], not node.name.startswith("_"))
            elif isinstance(node, ast.ClassDef):
                sig = lines[node.lineno - 1].strip() if node.lineno - 1 < len(lines) else node.name
                bases = [ast.unparse(b) for b in node.bases]
                sid = ctx.add_symbol(rel, node.name, "class", node.lineno, sig[:120], not node.name.startswith("_"),
                                     {"heritage": [f"extends:{b}" for b in bases]} if bases else None)
                local_classes[node.name] = sid
                for base in bases:
                    if base in local_classes:
                        ctx.add_edge(sid, local_classes[base], "EXTENDS", ctx.evidence(rel, node.lineno))
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                if isinstance(node, ast.Import):
                    specs = [(alias.name, 0) for alias in node.names]
                else:
                    specs = [(node.module or "", node.level)]
                for module, level in specs:
                    target = _module_to_file(ctx, rel, module, level)
                    if target:
                        ctx.add_file(target)
                        ctx.add_edge(ctx.file_id(rel), ctx.file_id(target), "IMPORTS", ctx.evidence(rel, node.lineno))
                    else:
                        name = module.split(".")[0] or "."
                        ctx.add_node(f"pkg:{name}", "Package", name, {}, ctx.evidence(rel, node.lineno))
                        ctx.add_edge(ctx.file_id(rel), f"pkg:{name}", "IMPORTS", ctx.evidence(rel, node.lineno))
        ctx.stats["python_files"] += 1

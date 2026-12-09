"""Best-effort line numbers of YAML keys, for graph evidence (KB_GRAPH_SPEC.md §3.1).

Handles what KB frontmatter / _meta.yaml actually use: top-level keys, nested mapping levels
(environments.<env>.<field>, repos.<comp>.<field>) and list items under a key (secrets[0]).
Anything else simply gets no line — evidence.line is optional.
"""
from __future__ import annotations

import re

_KEY_RE = re.compile(r"^(\s*)(- )?([A-Za-z_][\w.\-]*):(\s|$)")


def key_lines(text: str, frontmatter: bool = True) -> dict[str, int]:
    lines = text.split("\n")
    start, end = 0, len(lines)
    if frontmatter:
        if not lines or not lines[0].startswith("---"):
            return {}
        start = 1
        for i in range(1, len(lines)):
            if lines[i].startswith("---"):
                end = i
                break
    out: dict[str, int] = {}
    path: list[tuple[int, str]] = []  # (indent, key)
    list_count: dict[str, int] = {}
    for i in range(start, end):
        raw = lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        match = _KEY_RE.match(raw)
        if not match:
            continue
        indent = len(match.group(1))
        is_item = bool(match.group(2))
        key = match.group(3)
        if is_item:
            while path and path[-1][0] > indent:
                path.pop()
            parent = ".".join(k for _, k in path)
            n = list_count.get(parent, 0)
            list_count[parent] = n + 1
            item = f"{parent}[{n}]" if parent else f"[{n}]"
            out.setdefault(item, i + 1)
            out.setdefault(f"{item}.{key}", i + 1)
            continue
        while path and path[-1][0] >= indent:
            path.pop()
        path.append((indent, key))
        out.setdefault(".".join(k for _, k in path), i + 1)
    return out

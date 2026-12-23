"""Thin helpers over tree-sitter (grammars from tree-sitter-language-pack).

Plain tree walks only — no Query/QueryCursor — so this does not depend on the query API that changed
between tree-sitter 0.2x releases. Text is sliced from the source bytes by node positions.
"""
from __future__ import annotations

from functools import lru_cache

from tree_sitter_language_pack import get_parser

LANG_BY_EXT = {
    ".ts": "typescript", ".mts": "typescript", ".cts": "typescript",
    ".tsx": "tsx",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
}


@lru_cache(maxsize=None)
def parser(lang: str):
    return get_parser(lang)


def parse(src: bytes, lang: str):
    return parser(lang).parse(src)


def text(node, src: bytes) -> str:
    return src[node.start_byte:node.end_byte].decode("utf-8", "replace")


def line(node) -> int:
    return node.start_point[0] + 1


def field(node, name: str):
    return node.child_by_field_name(name)


def named(node) -> list:
    return [c for c in node.children if c.is_named]


def walk(node):
    """Depth-first, document order."""
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(current.children))


def string_value(node, src: bytes) -> str | None:
    """Literal value of a plain string or a template string without substitutions; else None."""
    if node.type == "string":
        return src[node.start_byte + 1:node.end_byte - 1].decode("utf-8", "replace")
    if node.type == "template_string" and not any(c.type == "template_substitution" for c in node.children):
        return src[node.start_byte + 1:node.end_byte - 1].decode("utf-8", "replace")
    return None


def template_parts(node, src: bytes) -> list[tuple[str, object]]:
    """Split a template string into ("text", str) and ("sub", expression_node) parts, in order."""
    parts: list[tuple[str, object]] = []
    pos = node.start_byte + 1
    end = node.end_byte - 1
    for child in node.children:
        if child.type != "template_substitution":
            continue
        if child.start_byte > pos:
            parts.append(("text", src[pos:child.start_byte].decode("utf-8", "replace")))
        inner = named(child)
        parts.append(("sub", inner[0] if inner else child))
        pos = child.end_byte
    if end > pos:
        parts.append(("text", src[pos:end].decode("utf-8", "replace")))
    return parts


def collapse(s: str, limit: int = 120) -> str:
    s = " ".join(s.split())
    return s if len(s) <= limit else s[: limit - 1] + "…"


def enclosing_top_level(node):
    """The direct child of `program` that contains node (or node itself)."""
    current = node
    while current.parent is not None and current.parent.type != "program":
        current = current.parent
    return current

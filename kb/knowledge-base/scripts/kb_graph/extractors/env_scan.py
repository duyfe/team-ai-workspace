"""env_scan — environment variables read by code → EnvVar + USES_ENV; URL values from committed env files.

Usage sources: process.env.X / process.env['X'] / import.meta.env.X (TS/JS via tree-sitter),
os.environ["X"] / os.getenv("X") (Python, regex). Value sources (decision 9.2, 2026-09-22): only files in
the repo listing (git ls-files), only values that parse as http(s) URLs, never for names that look like
secrets (KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL), userinfo stripped. Non-URL values are dropped in memory
and never written anywhere.
"""
from __future__ import annotations

import posixpath
import re
from urllib.parse import urlparse, urlunparse

import yaml

from .. import tsq
from ..code_graph import Context
from .ts_js import ParsedFile

SECRET_NAME_RE = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|PRIVATE", re.I)
ENV_MEMBER_RE = re.compile(r"^(?:process\.env|import\.meta\.env)$")
PY_ENV_RE = re.compile(r"""os\.(?:environ(?:\.get)?\s*[\[(]|getenv\()\s*['"]([A-Za-z_][A-Za-z0-9_]*)['"]""")
ENV_DIRS = {"environments", "enviroments", "envs", "env"}


def _is_env_file(rel: str) -> bool:
    base = posixpath.basename(rel)
    if base == ".env" or base.startswith(".env.") or base.endswith(".env"):
        return True
    parent = posixpath.basename(posixpath.dirname(rel))
    return parent in ENV_DIRS and base.endswith((".yml", ".yaml", ".env"))


def _url_only(value) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip().strip("'\"").split(" #")[0].strip()
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    netloc = parsed.netloc.rsplit("@", 1)[-1]  # strip user:pass@
    return urlunparse((parsed.scheme, netloc, parsed.path, "", "", ""))


def _env_file_values(ctx: Context, rel: str) -> dict[str, str]:
    """NAME → URL for URL-shaped, non-secret-named entries of one env file."""
    text = ctx.read(rel)
    entries: dict[str, object] = {}
    if rel.endswith((".yml", ".yaml")):
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError:
            data = None
        if isinstance(data, dict):
            entries = {str(k): v for k, v in data.items()}
    else:
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.removeprefix("export ").partition("=")
            entries[key.strip()] = value
    out: dict[str, str] = {}
    for name, value in entries.items():
        if SECRET_NAME_RE.search(name):
            ctx.stats["env_values_rejected"] += 1
            continue
        url = _url_only(value)
        if url is None:
            ctx.stats["env_values_rejected"] += 1
            continue
        out[name] = url
    return out


def extract(ctx: Context) -> None:
    usage: dict[str, dict[str, list[int]]] = {}  # name → rel → lines

    def record(name: str, rel: str, line: int) -> None:
        usage.setdefault(name, {}).setdefault(rel, []).append(line)

    for rel in ctx.files:
        pf: ParsedFile | None = ctx.parsed.get(rel)
        if pf is not None:
            for node in tsq.walk(pf.root):
                if node.type == "member_expression":
                    obj, prop = tsq.field(node, "object"), tsq.field(node, "property")
                    if obj is not None and prop is not None and ENV_MEMBER_RE.match(tsq.text(obj, pf.src)):
                        record(tsq.text(prop, pf.src), rel, tsq.line(node))
                elif node.type == "subscript_expression":
                    obj, index = tsq.field(node, "object"), tsq.field(node, "index")
                    if obj is not None and index is not None and ENV_MEMBER_RE.match(tsq.text(obj, pf.src)):
                        literal = tsq.string_value(index, pf.src)
                        if literal:
                            record(literal, rel, tsq.line(node))
                elif node.type == "variable_declarator":
                    name, value = tsq.field(node, "name"), tsq.field(node, "value")
                    if name is not None and value is not None and name.type == "object_pattern" and ENV_MEMBER_RE.match(tsq.text(value, pf.src)):
                        for child in tsq.named(name):
                            if child.type == "shorthand_property_identifier_pattern":
                                record(tsq.text(child, pf.src), rel, tsq.line(node))
                            elif child.type in ("pair_pattern", "object_assignment_pattern"):
                                key = tsq.field(child, "key") or tsq.field(child, "left")
                                if key is not None:
                                    record(tsq.text(key, pf.src).split(":")[0].strip(), rel, tsq.line(node))
        elif rel.endswith(".py"):
            for i, text in enumerate(ctx.read(rel).splitlines(), start=1):
                for match in PY_ENV_RE.finditer(text):
                    record(match.group(1), rel, i)

    url_values: dict[str, dict[str, str]] = {}
    for rel in ctx.files:
        if _is_env_file(rel):
            for name, url in _env_file_values(ctx, rel).items():
                url_values.setdefault(name, {})[rel] = url

    for name in sorted(usage):
        vid = ctx.envvar_id(name)
        first_rel = sorted(usage[name])[0]
        props: dict = {"name": name}
        if name in url_values:
            props["url_values"] = dict(sorted(url_values[name].items()))
        ctx.add_node(vid, "EnvVar", name, props, ctx.evidence(first_rel, usage[name][first_rel][0]))
        for rel, lines in sorted(usage[name].items()):
            ctx.add_file(rel)
            ctx.add_edge(ctx.file_id(rel), vid, "USES_ENV", ctx.evidence(rel, lines[0]), {"loc": f"{rel}:{lines[0]}", "count": len(lines)})
        ctx.stats["env_vars"] += 1
    ctx.stats["env_url_values"] = sum(len(v) for name, v in url_values.items() if name in usage)
    ctx.stats["env_file_only"] = len([n for n in url_values if n not in usage])

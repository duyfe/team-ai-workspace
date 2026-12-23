"""contentful — content model links (KB_GRAPH_UPGRADE_PLAN.md §3.4), literals only:
  CONSUMES_CONTENT  CodeFile → ctype:<proj>:<id>   from `content_type: 'id'` / getEntries({ content_type })
  DEFINES_CONTENT   CodeFile → ctype:<proj>:<id>   from migration.createContentType('id')/editContentType('id')
                                                    and content-model export JSON (contentTypes[].sys.id)
Dynamic ids are counted in stats.dynamic_content_refs.
"""
from __future__ import annotations

import json
import re

from ..code_graph import Context

CONSUME_RE = re.compile(r"""content_type\s*[:=]\s*['"]([\w-]+)['"]""")
CONSUME_DYNAMIC_RE = re.compile(r"""content_type\s*[:=]\s*(?!['"])[\w.$]+""")
DEFINE_RE = re.compile(r"""\.(?:createContentType|editContentType)\(\s*['"]([\w-]+)['"]""")
TEXT_EXTS = (".ts", ".tsx", ".js", ".mjs", ".cjs", ".vue")


def extract(ctx: Context) -> None:
    def ctype(cid: str) -> str:
        node_id = f"ctype:{ctx.project}:{cid}"
        ctx.add_node(node_id, "ContentType", cid, {}, ctx.evidence(rel))
        return node_id

    for rel in ctx.files:
        if rel.endswith(TEXT_EXTS):
            text = ctx.read(rel)
            if "content_type" not in text and "ContentType(" not in text:
                continue
            for i, line in enumerate(text.splitlines(), start=1):
                for match in CONSUME_RE.finditer(line):
                    ctx.add_file(rel)
                    ctx.add_edge(ctx.file_id(rel), ctype(match.group(1)), "CONSUMES_CONTENT", ctx.evidence(rel, i), {"match": "literal"})
                    ctx.stats["content_refs"] += 1
                if CONSUME_DYNAMIC_RE.search(line):
                    ctx.stats["dynamic_content_refs"] += 1
                for match in DEFINE_RE.finditer(line):
                    ctx.add_file(rel)
                    ctx.add_edge(ctx.file_id(rel), ctype(match.group(1)), "DEFINES_CONTENT", ctx.evidence(rel, i), {"match": "migration"})
                    ctx.stats["content_defs"] += 1
        elif rel.endswith(".json") and ("content" in rel.lower() or "export" in rel.lower()) and (ctx.repo / rel).stat().st_size < 5_000_000:
            try:
                data = json.loads(ctx.read(rel))
            except json.JSONDecodeError:
                continue
            types = data.get("contentTypes") if isinstance(data, dict) else None
            if not isinstance(types, list):
                continue
            for entry in types:
                cid = ((entry or {}).get("sys") or {}).get("id") if isinstance(entry, dict) else None
                if cid:
                    ctx.add_file(rel, lang="json")
                    ctx.add_edge(ctx.file_id(rel), ctype(str(cid)), "DEFINES_CONTENT", ctx.evidence(rel), {"match": "export-json"})
                    ctx.stats["content_defs"] += 1

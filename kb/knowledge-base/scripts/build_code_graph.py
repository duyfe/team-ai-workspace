#!/usr/bin/env python3
"""Build the code-layer graph of one component repo (KB_GRAPH_SPEC.md §3.2).

  python3 scripts/build_code_graph.py --repo ~/projects/.../acme-web \\
      --project acme --component acme-web [--out graph/code/acme--acme-web.json]
      [--extractors ts_js,express,nextjs,http_call,env_scan] [--exclude GLOB ...]

Extractors are auto-detected from the repo (package.json deps, imports) unless --extractors is given.
Output is deterministic for the same commit. Files > 10 MB are refused (use --exclude).
Exit code: 0 ok, 1 error.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb_graph.code_graph import DEFAULT_EXCLUDES, SIZE_LIMIT, build_code_graph  # noqa: E402
from kb_graph.schema import dumps  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", required=True, help="path to the component repo (git checkout)")
    parser.add_argument("--project", required=True, help="KB project slug, e.g. acme")
    parser.add_argument("--component", required=True, help="KB component name = repo name, e.g. acme-web")
    parser.add_argument("--out", default=None, help="output JSON (default: <kb>/graph/code/<project>--<component>.json)")
    parser.add_argument("--extractors", default=None, help="comma-separated override, e.g. ts_js,express,env_scan")
    parser.add_argument("--exclude", action="append", default=[], help="extra exclude glob (repeatable)")
    parser.add_argument("--kb-root", default=None, help="KB root (default: parent of scripts/)")
    args = parser.parse_args()

    kb_root = Path(args.kb_root).resolve() if args.kb_root else Path(__file__).resolve().parent.parent
    out = Path(args.out) if args.out else kb_root / "graph" / "code" / f"{args.project}--{args.component}.json"
    extractors = [e.strip() for e in args.extractors.split(",") if e.strip()] if args.extractors else None
    excludes = tuple(DEFAULT_EXCLUDES) + tuple(args.exclude)

    try:
        doc = build_code_graph(args.repo, args.project, args.component, extractors=extractors, excludes=excludes)
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR   {exc}")
        return 1
    payload = dumps(doc)
    if len(payload.encode("utf-8")) > SIZE_LIMIT:
        print(f"ERROR   output is {len(payload) / 1e6:.1f} MB > 10 MB — narrow with --exclude (defaults: {', '.join(DEFAULT_EXCLUDES)})")
        return 1
    if doc["stats"].get("errors"):
        for line in doc["stats"]["errors"]:
            print(f"ERROR   {line}")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(payload, encoding="utf-8")

    stats = doc["stats"]
    for line in stats.get("notes", [])[:20]:
        print(f"NOTE    {line}")
    print(f"OK: {out} — {stats['nodes']} nodes, {stats['edges']} edges, "
          f"{stats.get('files_total', 0)} files, extractors={','.join(doc['extractors'])}, "
          f"HEAD={doc['generated_from'] or 'n/a'}{' (dirty)' if doc['dirty'] else ''}")
    print("        node types: " + ", ".join(f"{k}={v}" for k, v in stats["node_types"].items()))
    print("        edge types: " + ", ".join(f"{k}={v}" for k, v in stats["edge_types"].items()))
    extra = {k: v for k, v in stats.items() if k not in ("nodes", "edges", "node_types", "edge_types", "notes", "errors")}
    if extra:
        print("        stats: " + ", ".join(f"{k}={v}" for k, v in extra.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())

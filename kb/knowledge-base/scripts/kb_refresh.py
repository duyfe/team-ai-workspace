#!/usr/bin/env python3
"""ONE command to run before a session: refresh everything that is stale.

  python3 knowledge-base/scripts/kb_refresh.py            # rebuild stale code graphs + index + SQLite, print status
  python3 knowledge-base/scripts/kb_refresh.py --all      # force-rebuild every component
  python3 knowledge-base/scripts/kb_refresh.py --status   # only print what is stale, change nothing
  python3 knowledge-base/scripts/kb_refresh.py --install-hooks   # enable KB hooks (core.hooksPath) + post-commit in each configured repo

A component is stale when its local repo HEAD differs from graph/code/<proj>--<comp>.json generated_from, the graph is
missing, or the repo is dirty (uncommitted changes are NOT indexed — commit first). The index is rebuilt whenever any KB
doc is newer than index/graph/_global.json or any code graph was rebuilt.
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import yaml

KB = Path(__file__).resolve().parent.parent
PY = sys.executable
HOOK_MARK = "# kb-graph hook"


def git(repo: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def load_config() -> dict:
    for candidate in (KB / "kb-mcp" / "kb-mcp.config.yaml", KB / "kb-mcp" / "kb-mcp.config.yaml.example"):
        if candidate.is_file():
            return yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
    return {}


def component_states(repos: dict[str, str]) -> list[dict]:
    rows = []
    for key in sorted(repos):
        project, _, component = key.partition("/")
        path = Path(repos[key]).expanduser()
        graph = KB / "graph" / "code" / f"{project}--{component}.json"
        row = {"key": key, "project": project, "component": component, "path": path, "graph": graph,
               "repo_missing": not path.is_dir(), "graph_missing": not graph.is_file(), "head": None, "graph_head": None, "dirty": False}
        if not row["repo_missing"]:
            row["head"] = git(path, "rev-parse", "HEAD")
            row["dirty"] = bool(git(path, "status", "--porcelain"))
        if not row["graph_missing"]:
            try:
                row["graph_head"] = json.loads(graph.read_text(encoding="utf-8")).get("generated_from")
            except (OSError, json.JSONDecodeError):
                row["graph_missing"] = True
        row["stale"] = (not row["repo_missing"]) and (row["graph_missing"] or (row["head"] and row["head"] != row["graph_head"]))
        rows.append(row)
    return rows


def kb_docs_newer_than_graph() -> Path | None:
    target = KB / "index" / "graph" / "_global.json"
    if not target.is_file():
        return Path("index/graph/_global.json (missing)")
    built = target.stat().st_mtime
    newest, newest_path = 0.0, None
    for folder in ("projects", "shared"):
        for path in (KB / folder).rglob("*"):
            if path.is_file() and path.suffix in (".md", ".yaml", ".yml") and path.stat().st_mtime > newest:
                newest, newest_path = path.stat().st_mtime, path
    return newest_path.relative_to(KB) if newest > built + 1 else None


def build_component(row: dict) -> bool:
    cmd = [PY, str(KB / "scripts" / "build_code_graph.py"), "--repo", str(row["path"]), "--project", row["project"], "--component", row["component"]]
    r = subprocess.run(cmd, capture_output=True, text=True)
    line = next((l for l in r.stdout.splitlines() if l.startswith(("OK:", "ERROR"))), (r.stderr.strip() or r.stdout.strip())[-300:])
    print(f"  {'built ' if r.returncode == 0 else 'FAILED'} {row['key']}: {line.split(' — ', 1)[-1][:110]}")
    return r.returncode == 0


def install_hooks(repos: dict[str, str]) -> None:
    # KB side: hooks are committed under knowledge-base/.githooks (pre-commit validates frontmatter;
    # post-merge/post-checkout rebuild the untracked index/). Enabling them is one git config away.
    kb_repo = KB.parent if (KB.parent / ".git").is_dir() else KB
    want = str((KB / ".githooks").relative_to(kb_repo))
    current = git(kb_repo, "config", "--get", "core.hooksPath")
    if current == want:
        print(f"  KB hooks already enabled (core.hooksPath={want})")
    elif current:
        print(f"  KB core.hooksPath is {current}, not {want} — merge the hooks from {want} manually")
    else:
        r = subprocess.run(["git", "-C", str(kb_repo), "config", "core.hooksPath", want], capture_output=True, text=True)
        print("  enabled KB hooks: core.hooksPath=" + want if r.returncode == 0
              else "  FAILED to set core.hooksPath: " + r.stderr.strip())
    for key in sorted(repos):
        project, _, component = key.partition("/")
        repo = Path(repos[key]).expanduser()
        hook_dir = repo / ".git" / "hooks"
        if not hook_dir.is_dir():
            continue
        body = (f"#!/bin/sh\n{HOOK_MARK} — rebuild this component's code graph after each commit (background)\n"
                f"({PY} {KB / 'scripts' / 'build_code_graph.py'} --repo {repo} --project {project} --component {component} "
                f">/dev/null 2>&1 && {PY} {KB / 'scripts' / 'build_index.py'} >/dev/null 2>&1) &\n")
        for name in ("post-commit", "post-merge"):
            hook = hook_dir / name
            if not hook.exists():
                hook.write_text(body, encoding="utf-8"); hook.chmod(hook.stat().st_mode | stat.S_IEXEC)
                print(f"  installed {name} hook: {key}")
            elif HOOK_MARK not in hook.read_text(encoding="utf-8"):
                print(f"  {name} exists without our marker in {key} — skipped (append manually)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--all", action="store_true", help="rebuild every component regardless of HEAD")
    parser.add_argument("--status", action="store_true", help="report only, change nothing")
    parser.add_argument("--install-hooks", action="store_true", help="install git hooks (KB pre-commit, repo post-commit/post-merge)")
    args = parser.parse_args()
    repos = load_config().get("repos") or {}
    if not repos:
        print("no repos in kb-mcp/kb-mcp.config.yaml — copy kb-mcp.config.yaml.example and edit paths")
        return 1
    if args.install_hooks:
        install_hooks(repos)
        return 0

    rows = component_states(repos)
    stale = [r for r in rows if r["stale"] or args.all and not r["repo_missing"]]
    dirty = [r["key"] for r in rows if r["dirty"]]
    missing = [r["key"] for r in rows if r["repo_missing"]]
    kb_newer = kb_docs_newer_than_graph()
    graph_dir = KB / "index" / "graph"
    mirrors_missing = not (graph_dir / "_global.sqlite").is_file() or any(
        not (graph_dir / f"{p.stem}.sqlite").is_file() for p in graph_dir.glob("*.json"))
    print(f"components: {len(rows)} | stale code graphs: {len([r for r in rows if r['stale']])} | dirty repos: {len(dirty)} | repo not found: {len(missing)}")
    print(f"KB docs newer than graph: {kb_newer or 'no'} | SQLite mirrors missing: {'yes' if mirrors_missing else 'no'}")
    for r in rows:
        if r["stale"] or r["dirty"]:
            print(f"  {'STALE ' if r['stale'] else '      '}{'DIRTY ' if r['dirty'] else '      '}{r['key']}: repo {str(r['head'] or '?')[:7]} vs graph {str(r['graph_head'] or '-')[:7]}")
    for key in missing:
        print(f"  MISSING {key}: {repos[key]}")
    if args.status:
        return 0

    failures = 0
    if stale:
        print(f"\nrebuilding {len(stale)} code graph(s)…")
        for r in stale:
            failures += 0 if build_component(r) else 1
    if stale or kb_newer or mirrors_missing or args.all:
        print("\nrebuilding index + partitions + SQLite…")
        r = subprocess.run([PY, str(KB / "scripts" / "build_index.py")], capture_output=True, text=True)
        print("  " + (r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:]))
        failures += 0 if r.returncode == 0 else 1
    else:
        print("\nnothing to rebuild — graph is fresh")
    if dirty:
        print(f"\nNOTE dirty repos (uncommitted changes are not indexed): {', '.join(dirty)}")
    print("done" if not failures else f"FAILED: {failures} step(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

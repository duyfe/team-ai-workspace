#!/usr/bin/env python3
"""Rollout helper: build the code graph of every component listed in kb-mcp/kb-mcp.config.yaml `repos`
(<project>/<component>: <local path>), then rebuild the index (merge into partitions).

  python3 scripts/build_all_code_graphs.py [--config kb-mcp/kb-mcp.config.yaml] [--only acme] [--no-index]

Missing local paths are skipped with a note. Exit 1 if any component build fails.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

KB = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(KB / "kb-mcp" / "kb-mcp.config.yaml"))
    parser.add_argument("--only", default=None, help="project slug filter")
    parser.add_argument("--no-index", action="store_true", help="skip build_index.py afterwards")
    args = parser.parse_args()
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8")) or {}
    repos: dict[str, str] = config.get("repos") or {}
    failures = 0
    for key in sorted(repos):
        project, _, component = key.partition("/")
        if args.only and project != args.only:
            continue
        path = Path(repos[key]).expanduser()
        if not path.is_dir():
            print(f"SKIP    {key}: {path} not found")
            continue
        cmd = [sys.executable, str(KB / "scripts" / "build_code_graph.py"), "--repo", str(path), "--project", project, "--component", component]
        result = subprocess.run(cmd, capture_output=True, text=True)
        summary = next((l for l in result.stdout.splitlines() if l.startswith(("OK:", "ERROR"))), result.stdout.strip().splitlines()[-1] if result.stdout.strip() else result.stderr.strip()[-300:])
        print(f"{'OK ' if result.returncode == 0 else 'ERR'}     {key}: {summary.split(' — ', 1)[-1] if result.returncode == 0 else summary}")
        if result.returncode != 0:
            failures += 1
    if not args.no_index:
        result = subprocess.run([sys.executable, str(KB / "scripts" / "build_index.py")], capture_output=True, text=True)
        print(result.stdout.strip().splitlines()[-1] if result.stdout.strip() else result.stderr[-500:])
        if result.returncode != 0:
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

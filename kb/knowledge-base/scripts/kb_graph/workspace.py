"""Monorepo detection (spec §2.4, 2026-09-22): npm/yarn `workspaces`, pnpm-workspace.yaml.

Each app root is a directory with its own package.json matched by a workspace glob. Framework extractors and
ENTRYPOINT run per app root. A repo without workspaces has a single app root "" (the repo itself).
"""
from __future__ import annotations

import posixpath
from dataclasses import dataclass, field
from fnmatch import fnmatch
from typing import Callable

import yaml

from .resolve import load_jsonc


@dataclass
class AppRoot:
    path: str  # relpath from repo root; "" = repo root
    name: str
    package: dict = field(default_factory=dict)

    @property
    def dependencies(self) -> dict:
        return {**(self.package.get("dependencies") or {}), **(self.package.get("devDependencies") or {})}


def detect_app_roots(files: set[str], read: Callable[[str], str]) -> list[AppRoot]:
    root_pkg = load_jsonc(read("package.json")) if "package.json" in files else {}
    globs = root_pkg.get("workspaces")
    if isinstance(globs, dict):
        globs = globs.get("packages")
    if not globs and "pnpm-workspace.yaml" in files:
        try:
            globs = (yaml.safe_load(read("pnpm-workspace.yaml")) or {}).get("packages")
        except yaml.YAMLError:
            globs = None
    roots: list[AppRoot] = []
    if isinstance(globs, list) and globs:
        pkg_dirs = sorted(posixpath.dirname(f) for f in files if posixpath.basename(f) == "package.json" and posixpath.dirname(f))
        for directory in pkg_dirs:
            if any(fnmatch(directory, str(g).rstrip("/")) for g in globs if not str(g).startswith("!")):
                pkg = load_jsonc(read(posixpath.join(directory, "package.json")))
                roots.append(AppRoot(path=directory, name=str(pkg.get("name") or directory), package=pkg))
    if not roots:
        roots = [AppRoot(path="", name=str(root_pkg.get("name") or "."), package=root_pkg)]
    return roots


def workspace_packages(roots: list[AppRoot]) -> dict[str, str]:
    return {r.name: r.path for r in roots if r.path and r.name and r.name != r.path}

"""Static import resolution for TS/JS: relative paths, tsconfig baseUrl/paths, npm workspace packages.

Anything else is an external package → ("pkg", <name>). No type-checking, file level only (spec §3.2).
"""
from __future__ import annotations

import json
import posixpath
import re
from typing import Callable

EXTS = (".ts", ".tsx", ".mts", ".js", ".jsx", ".mjs", ".cjs", ".d.ts", ".json", ".vue")
INDEX = tuple(f"/index{e}" for e in (".ts", ".tsx", ".js", ".jsx", ".mjs"))
BUILD_DIRS = ("dist", "build", "lib", "out", ".output")


def _strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments outside string literals (globs like **/*.ts inside strings stay intact)."""
    out: list[str] = []
    i, n = 0, len(text)
    in_string = False
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
            out.append(ch)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def load_jsonc(text: str) -> dict:
    """package.json / tsconfig.json: strict JSON first, then comments + trailing commas tolerated."""
    for candidate in (text, _strip_jsonc(text), re.sub(r",(\s*[}\]])", r"\1", _strip_jsonc(text))):
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        return data if isinstance(data, dict) else {}
    return {}


def match_pattern(pattern: str, spec: str) -> str | None:
    """tsconfig `paths` pattern match; returns the '*' capture ('' for exact) or None."""
    if "*" not in pattern:
        return "" if pattern == spec else None
    prefix, suffix = pattern.split("*", 1)
    if spec.startswith(prefix) and spec.endswith(suffix) and len(spec) >= len(prefix) + len(suffix):
        return spec[len(prefix): len(spec) - len(suffix)]
    return None


def source_candidates(root: str, rel: str) -> list[str]:
    """(root, dist/app.js) → [root/dist/app.js, root/app.js, root/src/app.js]; extension mapping in try_file."""
    if rel.startswith("./"):
        rel = rel[2:]
    parts = rel.split("/")
    out = [posixpath.join(root, rel)]
    if len(parts) > 1 and parts[0] in BUILD_DIRS:
        rest = "/".join(parts[1:])
        out += [posixpath.join(root, rest), posixpath.join(root, "src", rest)]
    return out


class Resolver:
    def __init__(self, files: set[str], read: Callable[[str], str], workspace_packages: dict[str, str]):
        self.files = files
        self.read = read
        self.workspace_packages = workspace_packages
        self._tsconfig: dict[str, dict | None] = {}
        self._entry: dict[str, str | None] = {}

    # ------------------------------------------------------------------ files
    def try_file(self, base: str) -> str | None:
        base = posixpath.normpath(base)
        if base.startswith("..") or base == ".":
            return None
        candidates = [base] + [base + e for e in EXTS] + [base + i for i in INDEX]
        stem, dot, ext = base.rpartition(".")
        if dot and ext in ("js", "jsx", "mjs", "cjs"):
            candidates += [stem + ".ts", stem + ".tsx", stem + ".mts"]
        for candidate in candidates:
            if candidate in self.files:
                return candidate
        return None

    def try_source(self, root: str, rel: str) -> str | None:
        for candidate in source_candidates(root, rel):
            found = self.try_file(candidate)
            if found:
                return found
        return None

    # ------------------------------------------------------------------ tsconfig
    def nearest_tsconfig(self, rel: str) -> dict | None:
        directory = posixpath.dirname(rel)
        while True:
            if directory in self._tsconfig:
                cfg = self._tsconfig[directory]
            else:
                path = posixpath.join(directory, "tsconfig.json") if directory else "tsconfig.json"
                cfg = self._load_tsconfig(path) if path in self.files else None
                self._tsconfig[directory] = cfg
            if cfg is not None:
                return cfg
            if not directory:
                return None
            directory = posixpath.dirname(directory)

    def _load_tsconfig(self, path: str, depth: int = 0) -> dict:
        directory = posixpath.dirname(path)
        data = load_jsonc(self.read(path))
        options = data.get("compilerOptions") or {}
        cfg: dict = {"dir": directory, "baseUrl_dir": None, "paths": {}, "paths_dir": directory}
        extends = data.get("extends")
        if isinstance(extends, str) and extends.startswith(".") and depth < 5:
            parent_path = self.try_file(posixpath.join(directory, extends)) or self.try_file(posixpath.join(directory, extends + ".json"))
            if parent_path and parent_path in self.files:
                parent = self._load_tsconfig(parent_path, depth + 1)
                cfg.update({k: parent[k] for k in ("baseUrl_dir", "paths", "paths_dir")})
        if options.get("baseUrl"):
            cfg["baseUrl_dir"] = posixpath.normpath(posixpath.join(directory, options["baseUrl"]))
        if options.get("paths"):
            cfg["paths"] = options["paths"]
            cfg["paths_dir"] = cfg["baseUrl_dir"] if cfg["baseUrl_dir"] is not None else directory
        return cfg

    # ------------------------------------------------------------------ resolve
    def resolve(self, from_file: str, spec: str) -> tuple[str, str]:
        """→ ("file", relpath) | ("pkg", name) | ("unresolved", spec)."""
        spec = spec.split("?", 1)[0]
        if not spec:
            return ("unresolved", spec)
        if spec.startswith("."):
            found = self.try_file(posixpath.join(posixpath.dirname(from_file), spec))
            return ("file", found) if found else ("unresolved", spec)
        if spec.startswith("/"):
            return ("unresolved", spec)
        cfg = self.nearest_tsconfig(from_file)
        if cfg:
            for pattern, targets in cfg["paths"].items():
                captured = match_pattern(pattern, spec)
                if captured is None or not isinstance(targets, list):
                    continue
                for target in targets:
                    found = self.try_file(posixpath.join(cfg["paths_dir"], str(target).replace("*", captured, 1)))
                    if found:
                        return ("file", found)
            if cfg["baseUrl_dir"] is not None:
                found = self.try_file(posixpath.join(cfg["baseUrl_dir"], spec))
                if found:
                    return ("file", found)
        for name, root in self.workspace_packages.items():
            if spec == name or spec.startswith(name + "/"):
                sub = spec[len(name):].lstrip("/")
                if sub:
                    found = self.try_file(posixpath.join(root, sub)) or self.try_file(posixpath.join(root, "src", sub))
                else:
                    found = self.entry_of(root)
                if found:
                    return ("file", found)
        if spec.startswith("node:"):
            return ("pkg", "node")
        parts = spec.split("/")
        name = "/".join(parts[:2]) if spec.startswith("@") and len(parts) > 1 else parts[0]
        return ("pkg", name)

    def entry_of(self, root: str) -> str | None:
        """Entry file of a package dir: package.json main/module/exports, else index/src/index."""
        if root in self._entry:
            return self._entry[root]
        found = None
        pkg_path = posixpath.join(root, "package.json") if root else "package.json"
        if pkg_path in self.files:
            pkg = load_jsonc(self.read(pkg_path))
            for key in ("main", "module"):
                value = pkg.get(key)
                if isinstance(value, str):
                    found = self.try_source(root, value)
                    if found:
                        break
            if not found:
                exports = pkg.get("exports")
                if isinstance(exports, str):
                    found = self.try_source(root, exports)
                elif isinstance(exports, dict):
                    dot = exports.get(".")
                    target = dot if isinstance(dot, str) else (dot or {}).get("import") or (dot or {}).get("default") if isinstance(dot, dict) else None
                    if isinstance(target, str):
                        found = self.try_source(root, target)
        if not found:
            found = self.try_file(posixpath.join(root, "index")) or self.try_file(posixpath.join(root, "src/index"))
        self._entry[root] = found
        return found

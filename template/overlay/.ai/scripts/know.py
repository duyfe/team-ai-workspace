#!/usr/bin/env python3
"""Project knowledge helper for the {{PROJECT}} AI workspace (stdlib only).

Knowledge lives in .ai/knowledge/ (rules: .ai/knowledge/README.md). Every document carries
frontmatter checked against .ai/knowledge/vocabulary.yaml (+ vocabulary.local.yaml); the index in
.ai/index/ is generated per machine and never committed.

  know.py check [--strict]       validate every knowledge file (exit 1 on ERROR; --strict: also on WARN)
  know.py index [--quiet]        check, then write .ai/index/ (knowledge.md, decisions.md,
                                 verification.md, knowledge.json); nothing is written while an ERROR remains
  know.py status [--json]        counts by verification status, overdue ADRs, old verifications, index freshness
  know.py find WORDS… [--component C] [--scope S] [--status S] [--json]
                                 search documents and ADRs (title, summary, tags, path) in the index
  know.py new doc COMPONENT SCOPE [--title T]
  know.py new adr "TITLE" [--component C] [--feature F012] [--type T]
                                 create from .ai/templates/knowledge/ (never overwrites)
  know.py verify FILE --by NAME --status verified|partially-verified|stale [--against HASH] [--note TEXT]
                                 record who checked a document against the code — only the verification
                                 block changes. The AI runs it only after that person says so.

Frontmatter uses a YAML subset (block maps, lists, lists of maps, inline [a, b] and {k: v}, plain / quoted
scalars, block scalars | >, comments). Anchors, tags, |2 indicators and tabs are errors, never guessed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import json
import os
import re
import sys
from pathlib import Path

if sys.platform == "win32" and not sys.flags.utf8_mode:   # Windows: UTF-8 for files and output (Vietnamese text)
    import subprocess
    os.environ["PYTHONUTF8"] = "1"
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv]).returncode)

AI = Path(__file__).resolve().parent.parent
KNOW = AI / "knowledge"
INDEX = AI / "index"
TEAM = AI / "TEAM.md"
TEMPLATES = AI / "templates" / "knowledge"

PROPOSED_MAX_DAYS = 30          # ADR still `proposed` after this → WARN (override: _meta.yaml settings.proposed_max_days)
VERIFIED_MAX_DAYS = 90          # verification older than this → WARN (override: settings.verified_max_days)
SECRET_PATTERNS = [r"AKIA[0-9A-Z]{16}", r"gh[pousr]_[A-Za-z0-9]{30,}", r"glpat-[A-Za-z0-9_-]{20,}",
                   r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"xox[baprs]-[A-Za-z0-9-]{10,}", r"AIza[0-9A-Za-z_-]{35}"]
DOC_REQUIRED = ["title", "component", "scope", "summary", "updated", "verification"]
ADR_REQUIRED = ["title", "date", "status", "type", "summary"]
VERIFIED = {"verified", "partially-verified"}
VERIFICATION_KEYS = {"status", "verified_by", "verified_at", "verified_against", "notes"}
SECRET_KEYS = {"name", "location", "env_var", "envs", "role"}
ENV_VOCAB = {"runtime": "runtime", "deploy": "deploy", "access_control": "access_control"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ADR_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*|adr-\d{4}-[a-z0-9][a-z0-9-]*)\.md$")
PLACEHOLDER = re.compile(r"^\s*(TODO|TBD|<[^>]*>)\s*$", re.I)


# ---------- YAML subset ----------

class YamlError(ValueError):
    def __init__(self, line: int, msg: str):
        super().__init__(f"line {line}: {msg}")
        self.line, self.msg = line, msg


_KEY = re.compile(r"""^("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^\s"'#\[\]{},&*!|>@`%\x00][^:\x00]*?)\s*:(?:\s+|$)""")
_INT = re.compile(r"^[-+]?(0|[1-9][0-9_]*)$")
_FLOAT = re.compile(r"^[-+]?(\d[\d_]*\.[\d_]*([eE][-+]\d+)?|\.[\d_]+([eE][-+]\d+)?)$")


def _is_item(s: str) -> bool:
    return s == "-" or s.startswith("- ")


def _strip_comment(line: str, q: str | None = None) -> tuple[str, str | None]:
    """Cut a '#' comment that is outside quotes (a quote only opens at the start of a scalar).
    q = quote still open from the previous line → (text, quote still open at the end of this line)."""
    i = 0
    while i < len(line):
        ch = line[i]
        if q:
            if ch == "\\" and q == '"':
                i += 2
                continue
            if ch == q:
                if q == "'" and line[i + 1:i + 2] == "'":
                    i += 2
                    continue
                q = None
        elif ch in "\"'":
            before = line[:i].rstrip()
            if before == "" or before[-1] in ":-[{,":
                q = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i], None
        i += 1
    return line, q


_BLOCK = re.compile(r"^(?P<head>(?:- )*(?:.*?:\s+|- ?)?)(?P<ind>[|>])(?P<chomp>[-+]?)(?P<digit>[0-9]?)$")
BLOCK_MARK = "\x00"                                  # token value standing for a block scalar parsed in _lines


def _block_value(kind: str, chomp: str, body: list[str], eof: bool = False) -> str:
    """Literal (|) or folded (>) block scalar; body = lines with the block indentation removed ('' = blank)."""
    trail = 0
    while body and body[-1] == "":
        body.pop()
        trail += 1
    if kind == "|":
        text = "\n".join(body)
    else:
        text, prev = "", None
        for line in body:
            if line == "":
                text += "\n"
                prev = "blank"
                continue
            more = line.startswith((" ", "\t"))
            if prev is None or prev == "blank":
                text += line
            elif prev == "text" and not more:
                text += " " + line
            else:
                text += "\n" + line
            prev = "more" if more else "text"
    if not body:
        return "\n" * trail if chomp == "+" else ""
    if eof and not trail:                            # input ends without a line break: there is none to keep
        return text
    return text + ("" if chomp == "-" else "\n" + ("\n" * trail if chomp == "+" else ""))


def _lines(text: str, start: int) -> list[list]:
    out = []
    q = None
    raws = text.split("\n")
    k = 0
    while k < len(raws):
        n, raw = start + k, raws[k].rstrip("\r")
        k += 1
        inside = q is not None
        body, q = _strip_comment(raw, q)
        body = body.rstrip()
        if not body.strip():
            continue
        if inside:                                  # continuation of a quoted scalar: keep the text as is
            out.append([n, len(body) - len(body.lstrip(" ")), body.strip()])
            continue
        lead = body[:len(body) - len(body.lstrip(" \t"))]
        if "\t" in lead:
            raise YamlError(n, "tab used for indentation (use spaces)")
        s = body.strip()
        if s in ("---", "..."):
            raise YamlError(n, "more than one YAML document is not supported")
        if s.startswith("? "):
            raise YamlError(n, "complex keys ('? ') are not supported")
        m = _BLOCK.match(s)
        if m and (m.group("head") == "" or m.group("head").rstrip().endswith((":", "-"))):
            if m.group("digit"):
                raise YamlError(n, "block scalar indentation indicators (|2) are not supported")
            head = m.group("head")
            parent = len(lead) + len(head) - len(head.lstrip("- ")) if head.startswith("-") and head.strip() != "-" else len(lead)
            block, indent = [], None
            while k < len(raws):
                r = raws[k].rstrip("\r")
                if r.strip() == "":
                    block.append("")
                    k += 1
                    continue
                ind = len(r) - len(r.lstrip(" "))
                if ind <= parent or (indent is not None and ind < indent):
                    break
                indent = ind if indent is None else indent
                block.append(r[indent:])
                k += 1
            out.append([n, len(lead), m.group("head") + BLOCK_MARK +
                        _block_value(m.group("ind"), m.group("chomp"), block,
                                     k == len(raws) and raws[-1].strip() != "").replace("\n", "\x01")])
            continue
        out.append([n, len(lead), s])
    return out


def _unquote(s: str, n: int):
    """Parse a quoted scalar at the start of s → (value, rest)."""
    q = s[0]
    out, i = [], 1
    while i < len(s):
        ch = s[i]
        if q == '"' and ch == "\\":
            nxt = s[i + 1:i + 2]
            out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\", "/": "/", " ": " ", "0": "\0"}.get(nxt, "\\" + nxt))
            i += 2
            continue
        if ch == q:
            if q == "'" and s[i + 1:i + 2] == "'":
                out.append("'")
                i += 2
                continue
            return "".join(out), s[i + 1:].strip()
        out.append(ch)
        i += 1
    raise YamlError(n, "unclosed quoted string")


def _plain(s: str):
    if s in ("true", "True", "TRUE"):
        return True
    if s in ("false", "False", "FALSE"):
        return False
    if s in ("null", "Null", "NULL", "~"):
        return None
    if _INT.match(s):
        return int(s.replace("_", ""))
    if _FLOAT.match(s):
        return float(s.replace("_", ""))
    return s


def _flow_depth(s: str) -> int:
    """Bracket depth at the end of s (quotes respected) — > 0 means the flow collection continues."""
    depth, q, i = 0, None, 0
    while i < len(s):
        ch = s[i]
        if q:
            if ch == "\\" and q == '"':
                i += 1
            elif ch == q:
                q = None
        elif ch in "\"'" and (i == 0 or s[i - 1] in " [{,:"):
            q = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        i += 1
    return depth


def _flow(s: str, n: int):
    """Flow collection: [a, b], {k: v}, nested, quoted or plain items."""
    s = s.strip()
    pos = 0

    def skip() -> None:
        nonlocal pos
        while pos < len(s) and s[pos] == " ":
            pos += 1

    def plain(stop: str) -> str:
        nonlocal pos
        start = pos
        while pos < len(s) and s[pos] not in stop:
            if s[pos] == ":" and ":" in stop and (pos + 1 == len(s) or s[pos + 1] in " ,]}"):
                break
            pos += 1
        return s[start:pos].strip()

    def node(stop: str):
        nonlocal pos
        skip()
        if pos >= len(s):
            raise YamlError(n, "unclosed flow collection")
        c = s[pos]
        if c == "[":
            pos += 1
            out = []
            while True:
                skip()
                if pos < len(s) and s[pos] == "]":
                    pos += 1
                    return out
                out.append(node(",]"))
                skip()
                if pos < len(s) and s[pos] == ",":
                    pos += 1
                elif pos < len(s) and s[pos] == "]":
                    continue
                else:
                    raise YamlError(n, "expected ',' or ']' in flow list")
        if c == "{":
            pos += 1
            out = {}
            while True:
                skip()
                if pos < len(s) and s[pos] == "}":
                    pos += 1
                    return out
                key = node(",}:")
                skip()
                val = None
                if pos < len(s) and s[pos] == ":":
                    pos += 1
                    skip()
                    val = None if pos < len(s) and s[pos] in ",}" else node(",}")
                if key in out:
                    raise YamlError(n, f"duplicate key '{key}'")
                out[key] = val
                skip()
                if pos < len(s) and s[pos] == ",":
                    pos += 1
                elif pos < len(s) and s[pos] == "}":
                    continue
                else:
                    raise YamlError(n, "expected ',' or '}' in flow map")
        if c in "\"'":
            rest_before = s[pos:]
            val, rest = _unquote(rest_before, n)
            pos = len(s) - len(rest)
            return val
        if c in "&*!|>@`%":
            raise YamlError(n, f"'{c}' is not supported inside a flow collection")
        text = plain(stop)
        return _plain(text) if text else None

    val = node("")
    skip()
    if pos != len(s):
        raise YamlError(n, f"unexpected text after flow collection: {s[pos:]!r}")
    return val


def _scalar(s: str, n: int):
    c = s[0]
    if c in "&*!":
        raise YamlError(n, "anchors, aliases and tags are not supported")
    if c in "|>":
        raise YamlError(n, "a block scalar indicator (| >) must end its line")
    if c in "@`%":
        raise YamlError(n, f"a plain value cannot start with '{c}' — quote it")
    if c in "[{":
        return _flow(s, n)
    if c in "\"'":
        val, rest = _unquote(s, n)
        if rest:
            raise YamlError(n, f"unexpected text after quoted string: {rest!r}")
        return val
    if ": " in s or s.endswith(":"):
        raise YamlError(n, f"': ' inside a plain value — quote it: {s!r}")
    return _plain(s)


class _Parser:
    def __init__(self, lines: list[list]):
        self.L, self.i = lines, 0

    def peek(self):
        return self.L[self.i] if self.i < len(self.L) else None

    def block(self, indent: int):
        ln = self.peek()
        if ln[2][0] in "[{":                            # flow collection on its own line(s)
            self.i += 1
            return self.value(ln[2], ln[0], -1)
        return self.seq(indent) if _is_item(ln[2]) else self.map(indent)

    def value(self, rest: str, n: int, indent: int):
        """Scalar after 'key:' or '- '; plain and quoted scalars may continue on deeper-indented lines."""
        if rest[0] == BLOCK_MARK:
            return rest[1:].replace("\x01", "\n")
        if rest[0] in "\"'":
            while True:
                try:
                    _unquote(rest, n)
                    break
                except YamlError:
                    nxt = self.peek()
                    if nxt is None or nxt[1] <= indent:
                        raise
                    rest += " " + nxt[2]
                    self.i += 1
        elif rest[0] in "[{":
            while _flow_depth(rest) > 0 and self.peek() is not None:
                rest += " " + self.peek()[2]
                self.i += 1
        elif rest[0] not in "|>&*!":
            while (nxt := self.peek()) is not None and nxt[1] > indent:
                rest += " " + nxt[2]
                self.i += 1
        return _scalar(rest, n)

    def map(self, indent: int) -> dict:
        res: dict = {}
        while (ln := self.peek()) is not None and ln[1] >= indent:
            n, ind, s = ln
            if ind > indent:
                raise YamlError(n, "unexpected indentation")
            if _is_item(s):
                raise YamlError(n, "list item where a 'key: value' was expected")
            m = _KEY.match(s)
            if not m:
                raise YamlError(n, f"expected 'key: value', got {s!r}")
            raw = m.group(1)
            key = _unquote(raw, n)[0] if raw[0] in "\"'" else raw
            if key in res:
                raise YamlError(n, f"duplicate key '{key}'")
            rest = s[m.end():].strip()
            self.i += 1
            if rest:
                res[key] = self.value(rest, n, indent)
            else:
                nxt = self.peek()
                if nxt is not None and (nxt[1] > indent or (nxt[1] == indent and _is_item(nxt[2]))):
                    res[key] = self.block(nxt[1])
                else:
                    res[key] = None
        return res

    def seq(self, indent: int) -> list:
        res: list = []
        while (ln := self.peek()) is not None and ln[1] >= indent:
            n, ind, s = ln
            if ind > indent:
                raise YamlError(n, "unexpected indentation")
            if not _is_item(s):
                break                                   # back to the parent map (key:\n- item at the same indent)
            item = s[1:].lstrip()
            col = ind + len(s) - len(item)
            if not item:
                self.i += 1
                nxt = self.peek()
                res.append(self.block(nxt[1]) if nxt is not None and nxt[1] > indent else None)
            elif _is_item(item):
                raise YamlError(n, "nested '- -' lists are not supported")
            elif _KEY.match(item):
                self.L[self.i] = [n, col, item]
                res.append(self.map(col))
            else:
                self.i += 1
                res.append(self.value(item, n, indent))
        return res


def parse_yaml(text: str, start_line: int = 1):
    """Parse the YAML subset. Raises YamlError (with the absolute line number) on anything outside it."""
    lines = _lines(text, start_line)
    if not lines:
        return None
    p = _Parser(lines)
    val = p.block(lines[0][1])
    if p.i < len(p.L):
        raise YamlError(p.L[p.i][0], f"unexpected content: {p.L[p.i][2]!r}")
    return val


def split_frontmatter(text: str):
    """→ (frontmatter text, first line number of it) or None when the file has no frontmatter."""
    lines = text.lstrip("\ufeff").split("\n")
    if not lines or lines[0].rstrip("\r").strip() != "---":
        return None
    for k in range(1, len(lines)):
        if lines[k].rstrip("\r").strip() in ("---", "..."):
            return "\n".join(lines[1:k]), 2
    raise YamlError(1, "frontmatter is not closed with '---'")


# ---------- helpers ----------

def die(msg: str, code: int = 1) -> None:
    print(f"know.py: {msg}", file=sys.stderr)
    sys.exit(code)


def slugify(text: str) -> str:
    import unicodedata
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:50] or "decision"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""


def rel(p: Path) -> str:
    try:
        return p.relative_to(AI).as_posix()
    except ValueError:
        return p.as_posix()


def section(text: str, title: str) -> str:
    m = re.search(rf"^##\s+(?:\d+\.\s*)?{re.escape(title)}.*?$(.*?)(?=^##\s|\Z)", text, flags=re.M | re.S | re.I)
    return re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S).strip() if m else ""


def team_names() -> set[str]:
    """Names in the first column of TEAM.md §2 'Members & roles' (the header row, in any language, is not a name)."""
    first = [line.strip().strip("|").split("|")[0].strip()
             for line in section(read(TEAM), "Members").splitlines() if line.lstrip().startswith("|")]
    sep = [bool(re.fullmatch(r":?-+:?", c)) for c in first] + [False]
    return {c for i, c in enumerate(first) if c and not sep[i] and not sep[i + 1]}


def to_date(v) -> dt.date | None:
    if isinstance(v, dt.date):
        return v
    if isinstance(v, str) and DATE_RE.match(v):
        try:
            return dt.date.fromisoformat(v)
        except ValueError:
            return None
    return None


def cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, list):
        v = ", ".join(str(x) for x in v)
    return str(v).replace("|", "\\|").replace("\n", " ").strip()


# ---------- model + checks ----------

class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def err(self, path: Path, line, msg: str) -> None:
        self.errors.append(f"ERROR {rel(path)}{f':{line}' if line else ''}: {msg}")

    def warn(self, path: Path, line, msg: str) -> None:
        self.warnings.append(f"WARN  {rel(path)}{f':{line}' if line else ''}: {msg}")


class Doc:
    """One knowledge file with parsed frontmatter."""

    def __init__(self, path: Path, fm: dict, fm_text: str, start: int):
        self.path, self.fm, self.fm_text, self.start = path, fm, fm_text, start

    def line(self, key: str) -> int:
        """Line of the first 'key:' in the frontmatter (best effort, for messages)."""
        for k, l in enumerate(self.fm_text.split("\n")):
            if re.match(rf"^\s*(- )?{re.escape(key)}\s*:", l):
                return self.start + k
        return self.start - 1


def load_yaml_file(path: Path, rep: Report, required: bool = True):
    if not path.is_file():
        if required:
            rep.err(path, None, "missing")
        return None
    try:
        return parse_yaml(read(path))
    except YamlError as e:
        rep.err(path, e.line, e.msg)
        return None


def load_vocab(rep: Report) -> dict:
    vocab: dict = {}
    for name, required in (("vocabulary.yaml", True), ("vocabulary.local.yaml", False)):
        path = KNOW / name
        data = load_yaml_file(path, rep, required)
        if data is None:
            continue
        if not isinstance(data, dict):
            rep.err(path, None, "must be a map of key → list of values")
            continue
        for key, values in data.items():
            if values is None:
                values = []
            if not isinstance(values, list) or any(isinstance(v, (dict, list)) for v in values):
                rep.err(path, None, f"'{key}' must be a list of plain values")
                continue
            vocab.setdefault(key, [])
            vocab[key] += [str(v) for v in values if str(v) not in vocab[key]]
    return vocab


def walk(rep: Report):
    """→ (docs, adrs) as lists of Doc; files without frontmatter are warned and skipped."""
    docs, adrs = [], []
    if not KNOW.is_dir():
        return docs, adrs
    for p in sorted(KNOW.rglob("*.md")):
        parts = p.relative_to(KNOW).parts
        if any(x.startswith((".", "_")) for x in parts[:-1]) or parts == ("README.md",):
            continue
        is_adr = "decisions" in parts[:-1]
        if is_adr and "template" in p.name:
            continue
        text = read(p)
        try:
            split = split_frontmatter(text)
            if split is None:
                rep.warn(p, None, "no frontmatter — not indexed")
                continue
            fm = parse_yaml(split[0], split[1])
        except YamlError as e:
            rep.err(p, e.line, e.msg)
            continue
        if not isinstance(fm, dict):
            rep.err(p, 2, "frontmatter must be a 'key: value' map")
            continue
        (adrs if is_adr else docs).append(Doc(p, fm, split[0], split[1]))
    return docs, adrs


def scan_secrets(rep: Report) -> None:
    if not KNOW.is_dir():
        return
    for p in sorted(KNOW.rglob("*")):
        parts = p.relative_to(KNOW).parts
        if not p.is_file() or any(x.startswith((".", "_imports")) for x in parts):
            continue
        if p.suffix.lower() not in {".md", ".yaml", ".yml", ".csv", ".json", ".txt"}:
            continue
        for n, line in enumerate(read(p).splitlines(), 1):
            for pat in SECRET_PATTERNS:
                if re.search(pat, line):
                    rep.err(p, n, f"looks like a secret value (pattern {pat}) — store only its name and location")


def component_of(doc: Doc) -> str:
    parts = doc.path.relative_to(KNOW).parts
    return "project" if len(parts) == 1 or parts[0] == "decisions" else parts[0]


def vocab_ok(rep: Report, doc: Doc, key: str, value, vocab: dict, vkey: str) -> None:
    allowed = vocab.get(vkey)
    if allowed is None:
        rep.err(doc.path, doc.line(key), f"vocabulary has no list '{vkey}'")
    elif str(value) not in allowed:
        rep.err(doc.path, doc.line(key), f"{key}: '{value}' is not in vocabulary [{vkey}] "
                                         f"(add it to knowledge/vocabulary.local.yaml first)")


def check_meta(rep: Report) -> dict:
    path = KNOW / "_meta.yaml"
    meta = load_yaml_file(path, rep)
    if meta is None:
        return {}
    if not isinstance(meta, dict):
        rep.err(path, None, "must be a map")
        return {}
    if not meta.get("project"):
        rep.err(path, None, "missing 'project'")
    comps = meta.get("components")
    if not isinstance(comps, dict) or not comps:
        rep.err(path, None, "missing 'components' (one entry per code repo / component folder)")
        comps = {}
    for name, c in comps.items():
        if not isinstance(c, dict) or not c.get("repo_url"):
            rep.warn(path, None, f"components.{name}: missing repo_url")
    for d in sorted(x for x in KNOW.iterdir() if x.is_dir()):
        if not d.name.startswith((".", "_")) and d.name != "decisions" and d.name not in comps:
            rep.err(d, None, f"folder '{d.name}' is not a component in _meta.yaml")
    return meta


def check_doc(rep: Report, doc: Doc, vocab: dict, comps: set, team: set, today: dt.date, max_verified: int) -> None:
    fm, p = doc.fm, doc.path
    for key in DOC_REQUIRED:
        if fm.get(key) in (None, "", [], {}):
            rep.err(p, doc.start - 1, f"missing required field '{key}'")
    comp = fm.get("component")
    if comp:
        expected = component_of(doc)
        if comp != expected:
            rep.err(p, doc.line("component"), f"component '{comp}' does not match its folder (expected '{expected}')")
        elif comp != "project" and comp not in comps:
            rep.err(p, doc.line("component"), f"component '{comp}' is not in _meta.yaml")
    if fm.get("scope"):
        vocab_ok(rep, doc, "scope", fm["scope"], vocab, "doc_scope")
    if fm.get("summary") is not None and (not isinstance(fm["summary"], str) or PLACEHOLDER.match(fm["summary"])):
        rep.err(p, doc.line("summary"), "summary not filled (1–2 sentences, indexed verbatim)")
    if fm.get("updated") is not None and not to_date(fm["updated"]):
        rep.err(p, doc.line("updated"), f"updated: '{fm['updated']}' is not YYYY-MM-DD")
    ver = fm.get("verification")
    if ver is not None:
        if not isinstance(ver, dict):
            rep.err(p, doc.line("verification"), "verification must be a map with 'status'")
        else:
            status = ver.get("status")
            if not status:
                rep.err(p, doc.line("verification"), "verification.status is required")
            else:
                vocab_ok(rep, doc, "status", status, vocab, "verification_status")
            for k in ver:
                if k not in VERIFICATION_KEYS:
                    rep.warn(p, doc.line(k), f"verification: unknown key '{k}'")
            if status in VERIFIED:
                by, at = ver.get("verified_by"), to_date(ver.get("verified_at"))
                if not by:
                    rep.err(p, doc.line("status"), f"status {status} needs verified_by (a TEAM.md name)")
                elif str(by) not in team:
                    rep.err(p, doc.line("verified_by"), f"verified_by '{by}' is not a member in TEAM.md §2")
                if not at:
                    rep.err(p, doc.line("status"), f"status {status} needs verified_at (YYYY-MM-DD)")
                elif (today - at).days > max_verified:
                    rep.warn(p, doc.line("verified_at"), f"verified {(today - at).days} days ago — re-verify against the code")
    envs = fm.get("environments")
    if envs is not None:
        if not isinstance(envs, dict):
            rep.err(p, doc.line("environments"), "environments must be a map env → attributes")
            envs = {}
        for env, attrs in envs.items():
            if not isinstance(attrs, dict):
                rep.err(p, doc.line(str(env)), f"environments.{env} must be a map")
                continue
            for k, vkey in ENV_VOCAB.items():
                if attrs.get(k) is not None:
                    vocab_ok(rep, doc, k, attrs[k], vocab, vkey)
    secrets = fm.get("secrets")
    if secrets is not None:
        if not isinstance(secrets, list):
            rep.err(p, doc.line("secrets"), "secrets must be a list of {name, location}")
            secrets = []
        for i, s in enumerate(secrets):
            if not isinstance(s, dict):
                rep.err(p, doc.line("secrets"), f"secrets[{i}] must be a map")
                continue
            label = s.get("name") or i
            if "value" in s:
                rep.err(p, doc.line("value"), f"secrets[{label}]: never store a secret value — name and location only")
            if not s.get("name"):
                rep.err(p, doc.line("secrets"), f"secrets[{i}]: 'name' is required (the secret id, not its value)")
            if not s.get("location"):
                rep.err(p, doc.line("secrets"), f"secrets[{label}]: 'location' is required")
            else:
                vocab_ok(rep, doc, "location", s["location"], vocab, "secret_location")
            if s.get("role") is not None:
                vocab_ok(rep, doc, "role", s["role"], vocab, "secret_role")
            for k in s:
                if k not in SECRET_KEYS | {"value"}:
                    rep.warn(p, doc.line(k), f"secrets[{label}]: unknown key '{k}'")
            for e in s.get("envs") or []:
                if isinstance(envs, dict) and envs and e not in envs:
                    rep.warn(p, doc.line("envs"), f"secrets[{label}]: env '{e}' is not under environments")
    src = fm.get("source")
    if src is not None:
        if not isinstance(src, dict) or not src.get("origin"):
            rep.err(p, doc.line("source"), "source needs 'origin'")
        else:
            vocab_ok(rep, doc, "origin", src["origin"], vocab, "origin")
    for key in ("tags", "integrations"):
        if fm.get(key) is not None and not isinstance(fm[key], list):
            rep.err(p, doc.line(key), f"{key} must be a list")


def check_adr(rep: Report, doc: Doc, vocab: dict, comps: set, names: set, today: dt.date, max_proposed: int) -> None:
    fm, p = doc.fm, doc.path
    for key in ADR_REQUIRED:
        if fm.get(key) in (None, "", [], {}):
            rep.err(p, doc.start - 1, f"ADR missing required field '{key}'")
    if not ADR_NAME.match(p.name):
        rep.warn(p, None, "ADR file name should be YYYY-MM-DD-<slug>.md")
    if fm.get("status"):
        vocab_ok(rep, doc, "status", fm["status"], vocab, "adr_status")
    if fm.get("type"):
        vocab_ok(rep, doc, "type", fm["type"], vocab, "adr_type")
    if fm.get("summary") is not None and (not isinstance(fm["summary"], str) or PLACEHOLDER.match(fm["summary"])):
        rep.err(p, doc.line("summary"), "summary not filled (problem + chosen option + main reason)")
    date = to_date(fm.get("date"))
    if fm.get("date") is not None and not date:
        rep.err(p, doc.line("date"), f"date: '{fm['date']}' is not YYYY-MM-DD")
    if component_of(doc) == "project":
        aff = fm.get("affects")
        if not isinstance(aff, list):
            rep.err(p, doc.start - 1, "project-level ADR needs 'affects: [component, …]' ([] for process decisions)")
        else:
            for c in aff:
                if c not in comps:
                    rep.err(p, doc.line("affects"), f"affects: '{c}' is not a component in _meta.yaml")
    if fm.get("feature") is not None and not re.fullmatch(r"F\d{3,}", str(fm["feature"])):
        rep.err(p, doc.line("feature"), f"feature: '{fm['feature']}' is not F<NNN>")
    if fm.get("status") == "proposed" and date and (today - date).days > max_proposed:
        rep.warn(p, doc.line("status"), f"still proposed after {(today - date).days} days — accept it or reject it")
    if fm.get("status") == "superseded" and not fm.get("superseded_by"):
        rep.warn(p, doc.line("status"), "superseded but no 'superseded_by'")
    for key in ("supersedes", "superseded_by", "related"):
        refs = fm.get(key)
        for ref in refs if isinstance(refs, list) else [refs] if refs else []:
            if Path(str(ref)).stem not in names:
                rep.warn(p, doc.line(key), f"{key}: ADR '{ref}' not found")


def check_integrations(rep: Report, docs: list) -> None:
    used: dict[str, list[Path]] = {}
    for d in docs:
        for v in d.fm.get("integrations") or [] if isinstance(d.fm.get("integrations"), list) else []:
            used.setdefault(str(v), []).append(d.path)
    norm = lambda s: re.sub(r"[\s_.-]", "", s.lower())
    for v, paths in used.items():
        if len(paths) != 1:
            continue
        near = [o for o in used if o != v and (norm(o) == norm(v) or difflib.SequenceMatcher(None, norm(o), norm(v)).ratio() > 0.85)]
        if near:
            rep.warn(paths[0], None, f"integrations: '{v}' is used only here and resembles {near} — typo?")


def check_all(today: dt.date | None = None):
    """Validate the knowledge folder → (report, docs, adrs, meta)."""
    today = today or dt.date.today()
    rep = Report()
    if not KNOW.is_dir():
        rep.err(KNOW, None, "knowledge folder missing")
        return rep, [], [], {}
    vocab = load_vocab(rep)
    meta = check_meta(rep)
    settings = meta.get("settings") if isinstance(meta.get("settings"), dict) else {}
    max_proposed = int(settings.get("proposed_max_days") or PROPOSED_MAX_DAYS)
    max_verified = int(settings.get("verified_max_days") or VERIFIED_MAX_DAYS)
    comps = set((meta.get("components") or {}).keys()) if isinstance(meta.get("components"), dict) else set()
    docs, adrs = walk(rep)
    team = team_names()
    names = {a.path.stem for a in adrs}
    for d in docs:
        check_doc(rep, d, vocab, comps, team, today, max_verified)
    for a in adrs:
        check_adr(rep, a, vocab, comps, names, today, max_proposed)
    check_integrations(rep, docs)
    scan_secrets(rep)
    return rep, docs, adrs, meta


# ---------- index ----------

def sources_hash() -> str:
    h = hashlib.sha256()
    files = [p for p in KNOW.rglob("*") if p.is_file() and not any(
        x.startswith((".", "_imports")) for x in p.relative_to(KNOW).parts)] if KNOW.is_dir() else []
    for p in sorted(files) + [TEAM]:
        h.update(rel(p).encode() + b"\0")
        h.update(p.read_bytes() if p.is_file() else b"")
    return h.hexdigest()


def doc_entry(d: Doc) -> dict:
    ver = d.fm.get("verification") if isinstance(d.fm.get("verification"), dict) else {}
    return {"path": rel(d.path), "component": d.fm.get("component"), "scope": d.fm.get("scope"),
            "title": d.fm.get("title"), "summary": d.fm.get("summary"), "updated": str(d.fm.get("updated") or ""),
            "verification": {"status": ver.get("status"), "by": ver.get("verified_by"),
                             "at": str(ver.get("verified_at") or "") or None},
            "tags": d.fm.get("tags") or []}


def adr_entry(a: Doc) -> dict:
    return {"path": rel(a.path), "component": component_of(a), "date": str(a.fm.get("date") or ""),
            "status": a.fm.get("status"), "type": a.fm.get("type"), "title": a.fm.get("title"),
            "summary": a.fm.get("summary"), "feature": a.fm.get("feature"), "affects": a.fm.get("affects") or []}


def verify_label(v: dict) -> str:
    s = v.get("status") or "?"
    return f"{s} ({v['by']}, {v['at']})" if s in VERIFIED and v.get("by") else s


def build_data(rep: Report, docs: list, adrs: list, meta: dict, today: dt.date) -> dict:
    settings = meta.get("settings") if isinstance(meta.get("settings"), dict) else {}
    max_proposed = int(settings.get("proposed_max_days") or PROPOSED_MAX_DAYS)
    max_verified = int(settings.get("verified_max_days") or VERIFIED_MAX_DAYS)
    d_entries = sorted((doc_entry(d) for d in docs), key=lambda e: (e["component"] != "project", str(e["component"]), e["path"]))
    a_entries = sorted((adr_entry(a) for a in adrs), key=lambda e: e["date"], reverse=True)
    counts: dict[str, int] = {}
    for e in d_entries:
        counts[e["verification"]["status"] or "?"] = counts.get(e["verification"]["status"] or "?", 0) + 1
    old = [e["path"] for e in d_entries if e["verification"]["status"] in VERIFIED and to_date(e["verification"]["at"])
           and (today - to_date(e["verification"]["at"])).days > max_verified]
    overdue = [e["path"] for e in a_entries if e["status"] == "proposed" and to_date(e["date"])
               and (today - to_date(e["date"])).days > max_proposed]
    return {"generated_at": today.isoformat(), "sources_hash": sources_hash(), "project": meta.get("project"),
            "components": sorted((meta.get("components") or {}).keys()) if isinstance(meta.get("components"), dict) else [],
            "docs": d_entries, "decisions": a_entries,
            "counts": {"docs": len(d_entries), "decisions": len(a_entries), "by_status": counts,
                       "verified_old": len(old), "proposed_overdue": len(overdue),
                       "errors": len(rep.errors), "warnings": len(rep.warnings)},
            "verified_old": old, "proposed_overdue": overdue}


HEADER = "<!-- Generated by know.py index ({date}) — do not edit; rebuild: python3 .ai/scripts/know.py index -->\n"


def render_knowledge(data: dict) -> str:
    out = [HEADER.format(date=data["generated_at"]),
           f"# Knowledge index — {data['project'] or '?'}\n",
           "One line per document. Open only the file you need; `verified` = answer from it, anything else = say its status.\n"]
    by_comp: dict[str, list] = {}
    for e in data["docs"]:
        by_comp.setdefault(str(e["component"]), []).append(e)
    for comp, rows in by_comp.items():
        out.append(f"\n## {comp}\n\n| Path | Scope | Verify | Updated | Summary |\n|---|---|---|---|---|")
        out += [f"| {e['path']} | {cell(e['scope'])} | {cell(verify_label(e['verification']))} | {cell(e['updated'])} "
                f"| {cell(e['summary'])} |" for e in rows]
    if not data["docs"]:
        out.append("\n_No documents yet._")
    return "\n".join(out) + "\n"


def render_decisions(data: dict) -> str:
    out = [HEADER.format(date=data["generated_at"]), "# Decision log\n",
           "One line per ADR (newest first). Read the summary here before opening an ADR.\n"]
    groups = [("Proposed (not applied yet)", lambda e: e["status"] == "proposed"),
              ("Accepted", lambda e: e["status"] == "accepted"),
              ("Other (rejected / deprecated / superseded)", lambda e: e["status"] not in ("proposed", "accepted"))]
    for title, pick in groups:
        rows = [e for e in data["decisions"] if pick(e)]
        out.append(f"\n## {title} — {len(rows)}\n")
        if rows:
            out.append("| Date | Status | Type | Component | Title | Summary | Path |\n|---|---|---|---|---|---|---|")
            out += [f"| {cell(e['date'])} | {cell(e['status'])} | {cell(e['type'])} | {cell(e['component'])} "
                    f"| {cell(e['title'])} | {cell(e['summary'])} | {e['path']} |" for e in rows]
    return "\n".join(out) + "\n"


def render_verification(data: dict) -> str:
    c = data["counts"]
    out = [HEADER.format(date=data["generated_at"]), "# Verification report\n",
           "| Status | Documents |\n|---|---|"]
    out += [f"| {s} | {n} |" for s, n in sorted(c["by_status"].items())]
    todo = [e for e in data["docs"] if e["verification"]["status"] not in VERIFIED]
    out.append(f"\n## Not verified — {len(todo)}\n")
    out += [f"- {e['path']} — {e['verification']['status']}" for e in todo] or ["_none_"]
    out.append(f"\n## Verified long ago — {len(data['verified_old'])}\n")
    out += [f"- {p}" for p in data["verified_old"]] or ["_none_"]
    out.append(f"\n## ADRs proposed too long — {len(data['proposed_overdue'])}\n")
    out += [f"- {p}" for p in data["proposed_overdue"]] or ["_none_"]
    return "\n".join(out) + "\n"


def write_index(data: dict) -> None:
    INDEX.mkdir(parents=True, exist_ok=True)
    files = {".gitignore": "*\n", "knowledge.md": render_knowledge(data), "decisions.md": render_decisions(data),
             "verification.md": render_verification(data),
             "knowledge.json": json.dumps(data, ensure_ascii=False, indent=1) + "\n"}
    for name, text in files.items():
        tmp = INDEX / f".{name}.tmp"
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, INDEX / name)


def index_state() -> dict:
    data = {}
    try:
        data = json.loads(read(INDEX / "knowledge.json") or "{}")
    except ValueError:
        pass
    if not data:
        return {"exists": False, "stale": True, "generated_at": None}
    return {"exists": True, "stale": data.get("sources_hash") != sources_hash(), "generated_at": data.get("generated_at")}


# ---------- commands ----------

def print_report(rep: Report, quiet: bool = False) -> None:
    for line in rep.errors + ([] if quiet else rep.warnings):
        print(line)
    if not quiet or rep.errors:
        print(f"check: {len(rep.errors)} error(s), {len(rep.warnings)} warning(s)")


def cmd_check(a) -> int:
    rep = check_all()[0]
    print_report(rep)
    return 1 if rep.errors or (a.strict and rep.warnings) else 0


def cmd_index(a) -> int:
    rep, docs, adrs, meta = check_all()
    print_report(rep, a.quiet)
    if rep.errors:
        print("index NOT written — fix the errors first (the previous index is kept)")
        return 1
    data = build_data(rep, docs, adrs, meta, dt.date.today())
    write_index(data)
    if not a.quiet:
        print(f"index written: {rel(INDEX)}/ — {len(docs)} document(s), {len(adrs)} ADR(s)")
    return 0


def cmd_status(a) -> int:
    today = dt.date.today()
    rep, docs, adrs, meta = check_all(today)
    data = build_data(rep, docs, adrs, meta, today)
    out = {**data["counts"], "index": index_state()}
    if a.json:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    by = ", ".join(f"{s} {n}" for s, n in sorted(out["by_status"].items())) or "none"
    ix = out["index"]
    print(f"knowledge: {out['docs']} document(s) ({by}), {out['decisions']} ADR(s)")
    print(f"attention: {out['proposed_overdue']} ADR(s) proposed too long, {out['verified_old']} old verification(s), "
          f"{out['errors']} error(s), {out['warnings']} warning(s)")
    print(f"index: {'missing' if not ix['exists'] else 'stale' if ix['stale'] else 'fresh'}"
          + (f" — built {ix['generated_at']}" if ix["exists"] else "")
          + (" → python3 .ai/scripts/know.py index" if ix["stale"] else ""))
    return 0


def ensure_index() -> tuple[Report, dict]:
    """Current index data: rebuilt (and written when valid) if missing or stale; never written with errors."""
    today = dt.date.today()
    state = index_state()
    if state["exists"] and not state["stale"]:
        return Report(), json.loads(read(INDEX / "knowledge.json"))
    rep, docs, adrs, meta = check_all(today)
    data = build_data(rep, docs, adrs, meta, today)
    if not rep.errors:
        write_index(data)
    return rep, data


def cmd_find(a) -> int:
    rep, data = ensure_index()
    words = [w.lower() for w in a.words]
    hits = []
    for kind, rows in (("doc", data["docs"]), ("adr", data["decisions"])):
        for e in rows:
            if a.component and str(e.get("component")) != a.component:
                continue
            if a.scope and (kind != "doc" or e.get("scope") != a.scope):
                continue
            status = e["verification"]["status"] if kind == "doc" else e.get("status")
            if a.status and status != a.status:
                continue
            hay = " ".join(str(x) for x in (e.get("path"), e.get("title"), e.get("summary"),
                                            " ".join(map(str, e.get("tags") or [])))).lower()
            if all(w in hay for w in words):
                hits.append({"kind": kind, "path": e["path"], "component": e.get("component"),
                             "scope": e.get("scope") if kind == "doc" else e.get("type"),
                             "status": verify_label(e["verification"]) if kind == "doc" else status,
                             "summary": e.get("summary")})
    if a.json:
        print(json.dumps({"hits": hits, "errors": len(rep.errors)}, ensure_ascii=False))
        return 0
    if rep.errors:
        print(f"note: knowledge has {len(rep.errors)} error(s) — index not written, results from the files as they are "
              "(know.py check)")
    for h in hits:
        print(f"{h['path']} · {h['scope']} · {h['status']} — {h['summary']}")
    print(f"{len(hits)} result(s)" + ("" if hits else " — knowledge has no entry for this"))
    return 0


def fill(template: str, values: dict) -> str:
    text = read(TEMPLATES / template)
    if not text:
        die(f"template missing: {rel(TEMPLATES / template)}")
    for k, v in values.items():
        text = text.replace(f"[[{k}]]", v)
    return text


def meta_components() -> set:
    try:
        meta = parse_yaml(read(KNOW / "_meta.yaml")) or {}
    except YamlError as e:
        die(f"knowledge/_meta.yaml line {e.line}: {e.msg}")
    comps = meta.get("components") if isinstance(meta, dict) else None
    return set(comps) if isinstance(comps, dict) else set()


def cmd_new(a) -> int:
    today = dt.date.today().isoformat()
    comps = meta_components()
    comp = a.component or "project"
    if comp != "project" and comp not in comps:
        die(f"component '{comp}' is not in knowledge/_meta.yaml (known: {', '.join(sorted(comps)) or 'none'})")
    rep = Report()
    vocab = load_vocab(rep)
    if a.kind == "doc":
        if a.scope not in vocab.get("doc_scope", []):
            die(f"scope '{a.scope}' is not in vocabulary [doc_scope]: {', '.join(vocab.get('doc_scope', []))}")
        path = KNOW / (f"{a.scope}.md" if comp == "project" else f"{comp}/{a.scope}.md")
        title = a.title or (f"{a.scope.replace('-', ' ').capitalize()}" + ("" if comp == "project" else f" — {comp}"))
        text = fill("doc.md", {"TITLE_YAML": yaml_value(title), "TITLE": title, "COMPONENT": comp, "SCOPE": a.scope, "DATE": today})
    else:
        if a.feature and not re.fullmatch(r"F\d{3,}", a.feature):
            die(f"feature '{a.feature}' is not F<NNN>")
        if a.type not in vocab.get("adr_type", []):
            die(f"type '{a.type}' is not in vocabulary [adr_type]: {', '.join(vocab.get('adr_type', []))}")
        folder = KNOW / "decisions" if comp == "project" else KNOW / comp / "decisions"
        base = f"{today}-{slugify(a.title)}"
        path, k = folder / f"{base}.md", 2
        while path.exists():
            path, k = folder / f"{base}-{k}.md", k + 1
        text = fill("adr.md", {"TITLE_YAML": yaml_value(a.title), "TITLE": a.title, "DATE": today, "TYPE": a.type,
                               "AFFECTS": "affects: []   # components this decision touches\n" if comp == "project" else "",
                               "FEATURE": a.feature or ""})
        if not a.feature:
            text = text.replace("feature: \n", "")
    if path.exists():
        die(f"{rel(path)} already exists — edit it instead")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"created {rel(path)} — fill 'summary' (and the body), then: python3 .ai/scripts/know.py check")
    return 0


def yaml_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def yaml_value(s: str) -> str:
    """s as a YAML scalar: plain when that parses back to the same string, else double-quoted."""
    try:
        if s and s == s.strip() and parse_yaml(f"k: {s}") == {"k": s}:
            return s
    except YamlError:
        pass
    return yaml_str(s)


def cmd_verify(a) -> int:
    path = next((p for p in (Path(a.file), AI / a.file, KNOW / a.file) if p.is_file()), None)
    if path is None:
        die(f"no such file: {a.file}")
    path = path.resolve()
    if KNOW.resolve() not in path.parents:
        die(f"{a.file} is not inside .ai/knowledge/")
    parts = path.relative_to(KNOW.resolve()).parts
    if "decisions" in parts[:-1] or parts[0].startswith("_") or path.suffix != ".md":
        die("only knowledge documents carry a verification (ADRs use status)")
    team = team_names()
    if a.by not in team:
        die(f"'{a.by}' is not a member in TEAM.md §2 ({', '.join(sorted(team)) or 'none'}) — the person who checked it, by name")
    if a.against and not re.fullmatch(r"[0-9a-f]{7,40}", a.against):
        die(f"--against '{a.against}' is not a commit hash")
    original = read(path)
    lines = original.split("\n")
    if not lines or lines[0].strip() != "---":
        die(f"{rel(path)} has no frontmatter")
    end = next((k for k in range(1, len(lines)) if lines[k].strip() in ("---", "...")), None)
    if end is None:
        die(f"{rel(path)}: frontmatter is not closed")
    by = yaml_value(a.by)
    block = ["verification:", f"  status: {a.status}", f"  verified_by: {by}",
             f"  verified_at: {dt.date.today().isoformat()}"]
    if a.against:
        block.append(f"  verified_against: {a.against}")
    if a.note:
        block.append(f"  notes: {yaml_str(a.note)}")
    start = next((k for k in range(1, end) if re.match(r"^verification\s*:", lines[k])), None)
    if start is None:
        new = lines[:end] + block + lines[end:]
    else:
        stop = start + 1
        while stop < end and (lines[stop].strip() == "" or lines[stop].startswith((" ", "\t"))):
            stop += 1
        new = lines[:start] + block + lines[stop:]
    text = "\n".join(new)
    try:
        fm = parse_yaml(split_frontmatter(text)[0])
        assert isinstance(fm, dict) and fm["verification"]["status"] == a.status
    except (YamlError, AssertionError, KeyError, TypeError) as e:
        die(f"could not rewrite the verification block safely ({e}) — file left unchanged")
    path.write_text(text, encoding="utf-8")
    print(f"{rel(path)}: verification → {a.status} by {a.by}" + (f" against {a.against}" if a.against else ""))
    return 0


def main() -> None:
    p = argparse.ArgumentParser(prog="know.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("check"); s.add_argument("--strict", action="store_true"); s.set_defaults(fn=cmd_check)
    s = sub.add_parser("index"); s.add_argument("--quiet", action="store_true"); s.set_defaults(fn=cmd_index)
    s = sub.add_parser("status"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_status)
    s = sub.add_parser("find"); s.add_argument("words", nargs="*"); s.add_argument("--component")
    s.add_argument("--scope"); s.add_argument("--status"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_find)
    s = sub.add_parser("new"); ns = s.add_subparsers(dest="kind", required=True)
    n = ns.add_parser("doc"); n.add_argument("component"); n.add_argument("scope"); n.add_argument("--title")
    n.set_defaults(fn=cmd_new, feature=None, type=None)
    n = ns.add_parser("adr"); n.add_argument("title"); n.add_argument("--component"); n.add_argument("--feature")
    n.add_argument("--type", default="architecture"); n.set_defaults(fn=cmd_new, scope=None)
    s = sub.add_parser("verify"); s.add_argument("file"); s.add_argument("--by", required=True)
    s.add_argument("--status", required=True, choices=["verified", "partially-verified", "stale"])
    s.add_argument("--against"); s.add_argument("--note"); s.set_defaults(fn=cmd_verify)
    a = p.parse_args()
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()

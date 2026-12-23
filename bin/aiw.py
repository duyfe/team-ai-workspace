#!/usr/bin/env python3
"""aiw — one tool for a team's AI work: project workspaces, feature lifecycle, knowledge base (stdlib only).

Clone the aiw template, run `aiw init` once, then add the projects you work on.

  aiw init --name TEAM [--remote URL]     make this clone your team's repo (in place); on a teammate's machine: set it up
  aiw add --name P [--remote URL]         add a project workspace: clone it when the remote has one, else create it
  aiw add --all                           team repo: clone every project in projects.json not on this machine
          [--path DIR] [--project "Full name"] [--code-repo REPO] [--prefix pj] [--track main] [--kb-project SLUG]
                                          (--path: register a workspace that already exists on disk)
  aiw <project> status                    one project: git, template version, features by stage, approvals, tasks
  aiw <project> flow <args>               that project's feature lifecycle (board, next F012, gate …)
  aiw <project> sync [--dry-run]          update its template-managed files (customized files get <file>.aiw-new)
  aiw <project> install <code-repo-path>  link it into a code repo (+ knowledge pointer CLAUDE.local.md)
  aiw <project> export | candidates       knowledge → project (its own part only) · project lessons → knowledge
  aiw <project> migrate knowledge [--dry-run]   move an older workspace's context/ + decisions/ into .ai/knowledge/
  aiw <project> share | path | remote [URL]   share the project workspace · its folder · show / set its remote
  aiw list | status [--json] [--save] | sync [--dry-run]   every project (--save: reports/ in a team repo)
  aiw share [--dry-run] [--no-push]       share team data: knowledge, projects.json, TEAM.md, reports/ (team repo only)
  aiw refresh | build | viewer | test | mcp | import <old-kb> | leaks | repath --from OLD | upgrade | doctor
  aiw cli                                 put `aiw` on PATH (macOS / Linux: symlink; Windows: prints the PATH command)

Same commands on macOS, Linux and Windows: bin/aiw (sh launcher), bin/aiw.cmd (cmd / PowerShell), bin/aiw.py (the
program). Windows needs Python 3.8+ and Git for Windows (its bash runs the workspace scripts).

aiw finds its folder from the current directory (any sub-folder, a project workspace included), so a single
`aiw` on PATH serves every team repo on the machine.

Two kinds of checkout share this code:
- the template (upstream): tooling + template + knowledge engine only. Knowledge data is ignored by a .gitignore in
  each data folder; tracked files must name no project, repo, client org or personal path (`aiw leaks`).
- a team repo (`aiw init`): the template's clone with the team's remote as origin; knowledge data is shared there
  (`aiw share`), tool updates come from upstream (`aiw upgrade`).
Machine data (hub/registry.json, hub/STATUS.md), the knowledge index, MCP config and venv are never committed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("PYTHONUTF8", "1")            # child processes (flow.py, KB scripts) read / write UTF-8 everywhere
if os.name == "nt" and not sys.flags.utf8_mode:      # Windows: restart this process in UTF-8 mode (Vietnamese text, ✅ ❌)
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv]).returncode)

WINDOWS = os.name == "nt"
def find_hub() -> Path:
    """The aiw folder that holds the current directory (so one `aiw` on PATH works in every team repo)."""
    if os.environ.get("AIW_HOME"):
        return Path(os.environ["AIW_HOME"]).expanduser().resolve()
    cwd = Path.cwd().resolve()
    for d in (cwd, *cwd.parents):
        if (d / "bin" / "aiw").is_file() and (d / "template" / ".aiw-managed").is_file():
            return d
    return Path(__file__).resolve().parent.parent


HUB = find_hub()
TEMPLATE = HUB / "template"
STATE = HUB / "hub"
REGISTRY = STATE / "registry.json"
STATUS_MD = STATE / "STATUS.md"
WORKSPACES = HUB / "workspaces"
KB_LINK = HUB / "kb"
KB_DIR = KB_LINK / "knowledge-base"
KB_DATA = ["projects", "graph", "index", "_imports"]
KB_SHARED = ["projects", "graph", "_imports"]            # shared by a team instance; ignored in the tool repo
TEAM_FILE = HUB / "aiw.team.json"
PROJECTS_FILE = HUB / "projects.json"          # team repo: project name → remote, kb project (no machine paths)
TEAM_MD = HUB / "TEAM.md"                       # team repo: members, roles, who works on which project
REPORTS = HUB / "reports"                       # team repo: saved cross-project status reports
TEAM_DATA = [PROJECTS_FILE.name, TEAM_MD.name, REPORTS.name]   # shared by `aiw share`, never in the template


def is_team() -> bool:
    return TEAM_FILE.is_file()


def sentinels() -> list[Path]:
    return [KB_DIR / d / ".gitignore" for d in KB_SHARED]
MANAGED_LIST = TEMPLATE / ".aiw-managed"
VARS = ["PROJECT", "PREFIX", "CODE_REPO", "TRACK", "BASE_BRANCH", "WS_BRANCH", "WS_REMOTE", "WS_NAME", "TODAY"]
ROOT_SKILLS = ["status", "flow", "req", "define", "plan", "ship", "learn"]   # also copied to the child root (init.sh)
SECRET_PATTERNS = [r"AKIA[0-9A-Z]{16}", r"gh[pousr]_[A-Za-z0-9]{30,}", r"glpat-[A-Za-z0-9_-]{20,}",
                   r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"xox[baprs]-[A-Za-z0-9-]{10,}", r"AIza[0-9A-Za-z_-]{35}"]


# ---------- helpers ----------

def die(msg: str, code: int = 2) -> None:
    print(f"aiw: {msg}", file=sys.stderr)
    sys.exit(code)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def git(*args: str, cwd: Path, check: bool = False) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        die(f"git {' '.join(args)} failed in {cwd}: {r.stderr.strip()}")
    return r.stdout.strip() if r.returncode == 0 else ""


def load_json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def registry() -> dict:
    return load_json(REGISTRY, {"children": {}, "kb": ""})


def save_registry(reg: dict) -> None:
    save_json(REGISTRY, reg)


def child(slug: str) -> tuple[str, dict]:
    reg = registry()
    if slug not in reg["children"]:
        die(f"no project '{slug}' — aiw list")
    return slug, reg["children"][slug]


def child_path(entry: dict) -> Path:
    return Path(os.path.expanduser(entry["path"]))


def template_version() -> str:
    head = git("log", "-1", "--format=%h", "--", "template", cwd=HUB) or "unknown"
    dirty = git("status", "--porcelain", "--", "template", cwd=HUB)
    return head + ("+dirty" if dirty else "")


def managed_patterns() -> list[str]:
    if not MANAGED_LIST.is_file():
        die(f"missing {MANAGED_LIST}")
    return [l.strip() for l in MANAGED_LIST.read_text().splitlines() if l.strip() and not l.startswith("#")]


def is_managed(rel: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(rel, p) for p in patterns)


# ---------- rendering (same result as init.sh) ----------

TOKEN = re.compile(r"\{\{(" + "|".join(VARS) + r")\}\}")


def render(values: dict) -> dict[str, bytes]:
    """Template → {relative path in the child: bytes}, with __PREFIX__ / __TRACK__ / __CODE_REPO__ renamed and {{VARS}} filled."""
    out: dict[str, bytes] = {}
    for src in sorted(TEMPLATE.rglob("*")):
        if not src.is_file() or src.name == ".DS_Store" or src == MANAGED_LIST:
            continue
        rel = src.relative_to(TEMPLATE).as_posix()
        rel = rel.replace("__PREFIX__", values["PREFIX"]).replace("__TRACK__", values["TRACK"]) \
                 .replace("__CODE_REPO__", values["CODE_REPO"])
        data = src.read_bytes()
        if b"{{" in data:
            try:
                text = data.decode("utf-8")
                data = TOKEN.sub(lambda m: values[m.group(1)], text).encode("utf-8")
            except UnicodeDecodeError:
                pass
        out[rel] = data
    return out


def write_file(dest: Path, data: bytes, executable: bool = False) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    if executable or dest.suffix in {".sh", ".py"} or "/hooks/" in dest.as_posix():
        dest.chmod(dest.stat().st_mode | 0o111)


def refresh_root_skills(root: Path, prefix: str) -> None:
    """Workspace-root copy of the skills managers use without a code repo (same as init.sh / sync.sh)."""
    for s in ROOT_SKILLS:
        src = root / "overlay" / ".claude" / "skills" / f"{prefix}-{s}"
        if src.is_dir():
            for tool_dir in (".claude", ".agents"):   # Claude Code · the shared location other AI tools read
                dst = root / tool_dir / "skills" / src.name
                shutil.rmtree(dst, ignore_errors=True)
                shutil.copytree(src, dst)


def config_values(cfg: dict) -> dict:
    return {k: cfg["vars"][k] for k in VARS}


def write_aiw(root: Path, cfg: dict, files: dict[str, str | None]) -> None:
    save_json(root / ".aiw" / "config.json", cfg)
    save_json(root / ".aiw" / "manifest.json", {"template_version": template_version(),
                                               "synced": dt.date.today().isoformat(), "files": files})


def make_vars(a, slug: str, ws_name: str) -> dict:
    return {"PROJECT": a.project, "PREFIX": a.prefix, "CODE_REPO": a.code_repo, "TRACK": a.track,
            "BASE_BRANCH": a.base_branch, "WS_BRANCH": a.ws_branch, "WS_REMOTE": a.remote or "<workspace-repo-git-url>",
            "WS_NAME": ws_name, "TODAY": dt.date.today().isoformat()}


def check_vars(v: dict) -> None:
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,20}", v["PREFIX"]) or v["PREFIX"] in {"status", "report"}:
        die(f"prefix '{v['PREFIX']}' must be lowercase letters/digits/dash and not clash with built-in commands")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", v["TRACK"]):
        die(f"track '{v['TRACK']}' must be a lowercase slug")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", v["CODE_REPO"]):
        die(f"code repo '{v['CODE_REPO']}' must be a folder name")


def team_projects() -> dict:
    return load_json(PROJECTS_FILE, {"projects": {}}).get("projects", {})


def record_project(slug: str, root: Path) -> None:
    """Team repo only: remember the project (name → remote, kb project) so teammates can `aiw add --all`."""
    if not is_team():
        return
    cfg = load_json(root / ".aiw" / "config.json", {})
    v = cfg.get("vars", {})
    remote = git("remote", "get-url", "origin", cwd=root) if (root / ".git").exists() else ""
    data = load_json(PROJECTS_FILE, {"projects": {}})
    old = data["projects"].get(slug, {})
    data["projects"][slug] = {"remote": remote, "kb_project": cfg.get("kb_project", ""), "project": v.get("PROJECT", slug),
                              "code_repo": v.get("CODE_REPO", ""), "added": old.get("added", dt.date.today().isoformat()),
                              "added_by": old.get("added_by", git("config", "user.name", cwd=HUB) or "")}
    save_json(PROJECTS_FILE, data)
    print(f"projects.json: '{slug}' recorded" + ("" if remote else " (no remote yet — teammates cannot get it: aiw "
                                                                   f"{slug} remote <url>)") + " · share with: aiw share")


def register(slug: str, root: Path, cfg: dict) -> None:
    reg = registry()
    reg["children"][slug] = {"path": str(root), "kb_project": cfg.get("kb_project", ""), "added": dt.date.today().isoformat()}
    save_registry(reg)


# ---------- commands: new / clone / adopt ----------

def cmd_new(a) -> None:
    slug = a.slug
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        die("slug must be lowercase letters, digits, dash")
    if slug in registry()["children"]:
        die(f"'{slug}' is already registered")
    root = Path(a.path).expanduser().resolve() if a.path else WORKSPACES / slug
    if root.exists() and any(root.iterdir()):
        die(f"{root} exists and is not empty")
    v = make_vars(a, slug, root.name)
    check_vars(v)
    patterns = managed_patterns()
    files: dict[str, str | None] = {}
    for rel, data in render(v).items():
        write_file(root / rel, data)
        if is_managed(rel, patterns):
            files[rel] = sha(data)
    refresh_root_skills(root, v["PREFIX"])
    summary = root / "overlay" / ".ai" / "PROJECT-STATUS-SUMMARY.md"
    summary.write_text(f"# Project status — summary (not generated yet)\n> Not generated yet. Run `/{v['PREFIX']}-status update`.\n")
    cfg = {"slug": slug, "vars": v, "kb_project": a.kb_project or "", "hub": "team-ai-workspace"}
    write_aiw(root, cfg, files)
    if a.git:
        git("init", "-q", "-b", v["WS_BRANCH"], cwd=root, check=True)
        if a.remote:
            git("remote", "add", "origin", a.remote, cwd=root, check=True)
    register(slug, root, cfg)
    print(f"created {root} (prefix /{v['PREFIX']}-…, track {v['TRACK']}, {len(files)} managed files)")
    print("next: fill TEAM.md / AGENTS.md / context, commit + push the project workspace yourself, then "
          f"aiw {slug} install <path-to-{v['CODE_REPO']}>")


def cmd_clone(a) -> None:
    tmp_slug = a.slug or re.sub(r"\.git$", "", a.url.rstrip("/").split("/")[-1].split(":")[-1])
    root = Path(a.path).expanduser().resolve() if a.path else WORKSPACES / tmp_slug
    if root.exists():
        die(f"{root} already exists")
    root.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["git", "clone", "-q", a.url, str(root)], capture_output=True, text=True)
    if r.returncode != 0:
        die(f"git clone failed: {r.stderr.strip()}")
    cfg = load_json(root / ".aiw" / "config.json", None)
    if not cfg:
        die(f"{root} has no .aiw/config.json — not a hub child; use 'aiw adopt {root} …' instead", 1)
    slug = a.slug or cfg["slug"]
    if slug in registry()["children"]:
        die(f"'{slug}' is already registered (clone kept at {root})")
    register(slug, root, cfg)
    refresh_root_skills(root, cfg["vars"]["PREFIX"])
    print(f"cloned {a.url} → {root}, registered as '{slug}'. next: aiw {slug} install <path-to-{cfg['vars']['CODE_REPO']}>")


def cmd_adopt(a) -> None:
    root = Path(a.path).expanduser().resolve()
    if not root.is_dir():
        die(f"{root} is not a folder")
    if a.slug in registry()["children"]:
        die(f"'{a.slug}' is already registered")
    if (root / ".aiw" / "config.json").exists() and not a.force:
        die(f"{root} already has .aiw/config.json — use 'aiw clone' style registration or --force")
    v = make_vars(a, a.slug, root.name)
    check_vars(v)
    patterns = managed_patterns()
    files: dict[str, str | None] = {}
    same = differ = missing = 0
    for rel, data in render(v).items():
        if not is_managed(rel, patterns):
            continue
        cur = root / rel
        if cur.is_file() and sha(cur.read_bytes()) == sha(data):
            files[rel] = sha(data); same += 1
        else:
            files[rel] = None          # unknown base: never overwrite, a later sync writes <file>.aiw-new
            differ += cur.is_file(); missing += not cur.is_file()
    cfg = {"slug": a.slug, "vars": v, "kb_project": a.kb_project or "", "hub": "team-ai-workspace", "adopted": True}
    write_aiw(root, cfg, files)
    register(a.slug, root, cfg)
    print(f"adopted {root} as '{a.slug}': {same} managed files identical to the template, {differ} customized, "
          f"{missing} missing. Only .aiw/ was written. Review with: aiw {a.slug} sync --dry-run")


# ---------- sync ----------

def plan_sync(root: Path, cfg: dict, manifest: dict) -> list[tuple[str, str, bytes | None]]:
    """[(action, rel, new_bytes)] — action: add, update, same, keep, conflict, resolved, delete, orphan."""
    patterns = managed_patterns()
    new = {rel: data for rel, data in render(config_values(cfg)).items() if is_managed(rel, patterns)}
    base_files: dict = manifest.get("files", {})
    pending: dict = manifest.get("pending", {})       # rel → template sha written as <file>.aiw-new last time
    plan = []
    for rel, data in sorted(new.items()):
        cur_p = root / rel
        base = base_files.get(rel, "absent")
        if not cur_p.exists():
            plan.append(("add", rel, data))
            continue
        cur = sha(cur_p.read_bytes())
        if cur == sha(data):
            plan.append(("same", rel, data))
        elif base is not None and base != "absent" and cur == base:
            plan.append(("update", rel, data))           # child untouched since last sync
        elif base is not None and base != "absent" and sha(data) == base:
            plan.append(("keep", rel, data))             # template unchanged, child customized
        elif pending.get(rel) == sha(data) and not cur_p.with_name(cur_p.name + ".aiw-new").exists():
            plan.append(("resolved", rel, data))         # user merged that template version and deleted .aiw-new
        else:
            plan.append(("conflict", rel, data))         # both changed, or unknown base (adopted)
    for rel, base in sorted(base_files.items()):
        if rel in new:
            continue
        p = root / rel
        if p.is_file() and base and sha(p.read_bytes()) == base:
            plan.append(("delete", rel, None))
        elif p.is_file():
            plan.append(("orphan", rel, None))           # removed from the template but customized here
    return plan


def cmd_sync(a) -> None:
    slugs = sorted(registry()["children"]) if a.all else [a.slug]
    if not slugs or slugs == [None]:
        die("give a slug or --all")
    for slug in slugs:
        _, entry = child(slug)
        root = child_path(entry)
        cfg = load_json(root / ".aiw" / "config.json", None)
        manifest = load_json(root / ".aiw" / "manifest.json", {"files": {}})
        if not cfg:
            print(f"{slug}: no .aiw/config.json at {root} — skipped")
            continue
        plan = plan_sync(root, cfg, manifest)
        counts: dict[str, int] = {}
        for act, _, _ in plan:
            counts[act] = counts.get(act, 0) + 1
        print(f"== {slug} ({root}) template {manifest.get('template_version', '?')} → {template_version()}: "
              + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
        for act, rel, _ in plan:
            if act not in {"same", "keep"}:
                print(f"  {act:<8} {rel}")
        if a.dry_run:
            continue
        files = dict(manifest.get("files", {}))
        pending = dict(manifest.get("pending", {}))
        for act, rel, data in plan:
            p = root / rel
            if act != "conflict":
                pending.pop(rel, None)
            if act in {"add", "update"}:
                write_file(p, data)
                files[rel] = sha(data)
                stale = p.with_name(p.name + ".aiw-new")
                if stale.exists():
                    stale.unlink()
            elif act == "same":
                files[rel] = sha(data)
            elif act == "keep":
                files[rel] = files.get(rel) or sha(data)
            elif act == "resolved":
                files[rel] = sha(data)                 # new base: the template version now merged into the file
            elif act == "conflict":
                write_file(p.with_name(p.name + ".aiw-new"), data)
                files[rel] = files.get(rel)            # base stays until the user merges and deletes .aiw-new
                pending[rel] = sha(data)
            elif act == "delete":
                p.unlink()
                files.pop(rel, None)
            elif act == "orphan":
                files.pop(rel, None)
        refresh_root_skills(root, cfg["vars"]["PREFIX"])
        save_json(root / ".aiw" / "manifest.json", {"template_version": template_version(),
                                                   "synced": dt.date.today().isoformat(), "files": files,
                                                   "pending": pending})
        n = counts.get("conflict", 0)
        print(f"  {slug}: synced." + (f" {n} customized file(s): compare with <file>.aiw-new, merge by hand, delete the "
                                      ".aiw-new file, then run sync again to record the new base." if n else "")
              + " Commit and share the child yourself.")


# ---------- status ----------

def flow_json(root: Path, *args: str):
    flow = root / "overlay" / ".ai" / "scripts" / "flow.py"
    if not flow.is_file():
        return None
    r = subprocess.run([sys.executable, str(flow), *args], capture_output=True, text=True)
    try:
        return json.loads(r.stdout) if r.returncode == 0 else None
    except json.JSONDecodeError:
        return None


def know_json(root: Path) -> dict | None:
    """`know.py status --json` of a child, None when it has no knowledge layer yet."""
    ai = root / "overlay" / ".ai"
    if not (ai / "scripts" / "know.py").is_file() or not (ai / "knowledge" / "_meta.yaml").is_file():
        return None
    r = subprocess.run([sys.executable, str(ai / "scripts" / "know.py"), "status", "--json"], capture_output=True, text=True)
    try:
        return json.loads(r.stdout) if r.returncode == 0 else None
    except json.JSONDecodeError:
        return None


def knowledge_cell(k: dict | None, slug: str) -> str:
    if not k:
        return f"— (aiw {slug} migrate knowledge)"
    by = k.get("by_status", {})
    out = f"{k['docs']} docs ({by.get('verified', 0)} verified) · {k['decisions']} ADR"
    flags = [f"{k['errors']} error(s)" if k.get("errors") else "", f"{k['proposed_overdue']} ADR proposed too long" if k.get("proposed_overdue") else "",
             f"{k['verified_old']} old verification(s)" if k.get("verified_old") else ""]
    flags = [f for f in flags if f]
    return out + (" · ⚠ " + ", ".join(flags) if flags else "")


def child_status(slug: str, entry: dict, tv: str) -> dict:
    root = child_path(entry)
    s = {"slug": slug, "path": str(root), "exists": root.is_dir(), "kb_project": entry.get("kb_project", "")}
    if not root.is_dir():
        return s
    manifest = load_json(root / ".aiw" / "manifest.json", {})
    s["template"] = manifest.get("template_version", "?")
    s["template_current"] = s["template"].split("+")[0] == tv.split("+")[0]
    s["aiw_new"] = sorted(str(p.relative_to(root)) for p in root.rglob("*.aiw-new"))
    if (root / ".git").exists():
        s["branch"] = git("branch", "--show-current", cwd=root)
        s["dirty"] = len([l for l in git("status", "--porcelain", cwd=root).splitlines() if l])
        s["remote"] = git("remote", "get-url", "origin", cwd=root)
        lr = git("rev-list", "--left-right", "--count", "@{u}...HEAD", cwd=root)
        s["behind"], s["ahead"] = (int(x) for x in lr.split()) if lr else (None, None)
    board = flow_json(root, "board", "--json") or []
    s["features_open"] = len(board)
    s["features_by_stage"] = {}
    for f in board:
        s["features_by_stage"][f["stage"]] = s["features_by_stage"].get(f["stage"], 0) + 1
    waiting = []
    for f in board:
        if "(hard)" in f.get("next_gate", ""):
            n = flow_json(root, "next", f["id"], "--json") or {}
            if n.get("action") == "await_approval":
                waiting.append(f"{f['id']} {n.get('gate', '')} → {n.get('approver', '')}")
    s["waiting_approval"] = waiting
    counts = flow_json(root, "counts", "--json") or {}
    total = counts.get("total", {})
    s["tasks_done"] = total.get("✅", 0)
    s["tasks_total"] = sum(total.values()) if total else 0
    s["knowledge"] = know_json(root)
    return s


def cmd_status(a) -> None:
    reg = registry()
    tv = template_version()
    rows = [child_status(slug, e, tv) for slug, e in sorted(reg["children"].items())]
    kb = kb_status()
    if a.json:
        print(json.dumps({"template_version": tv, "mode": "team" if is_team() else "tool", "kb": kb, "children": rows},
                         ensure_ascii=False, indent=2))
        return
    lines = [f"# Hub status — {dt.date.today().isoformat()} (template {tv})", "",
             "| Child | Git | Template | Features (open · by stage) | Waiting approval | Tasks ✅/all | Knowledge |",
             "|---|---|---|---|---|---:|---|"]
    for s in rows:
        if not s["exists"]:
            lines.append(f"| {s['slug']} | ⚠ missing: {s['path']} | | | | | |")
            continue
        g = "no git"
        if "branch" in s:
            g = f"{s['branch']} · {s['dirty']} changed"
            if s.get("ahead") is not None:
                g += f" · ↑{s['ahead']} ↓{s['behind']}"
            elif not s.get("remote"):
                g += " · local only"
        t = ("✅ " if s["template_current"] else "⚠ behind ") + s["template"] + (f" · {len(s['aiw_new'])} .aiw-new" if s["aiw_new"] else "")
        stages = ", ".join(f"{k} {v}" for k, v in s["features_by_stage"].items())
        lines.append(f"| {s['slug']} | {g} | {t} | {s['features_open']}" + (f" · {stages}" if stages else "")
                     + f" | {'; '.join(s['waiting_approval']) or '—'} | {s['tasks_done']}/{s['tasks_total']} "
                     f"| {knowledge_cell(s['knowledge'], s['slug'])} |")
    if not rows:
        lines.append("| (none) | create one: aiw add --name <project> [--remote <url>] | | | | | |")
    if kb.get("path"):
        lines += ["", f"KB: {kb['projects']} projects · {kb['docs']} docs · {kb['code_graphs']} code graphs · index "
                  f"{kb['index_generated'] or 'not built'} · data " + ("shared in this team repo (aiw share)" if kb["shared"] else "local only")
                  + " (stale? aiw refresh)"]
    else:
        lines += ["", "KB: engine missing (kb/knowledge-base)"]
    missing = sorted(k for k in team_projects() if k not in reg["children"])
    if missing:
        lines += [f"Team projects not on this machine: {', '.join(missing)} (aiw add --all)"]
    text = "\n".join(lines) + "\n"
    STATE.mkdir(exist_ok=True)
    STATUS_MD.write_text(text, encoding="utf-8")
    print(text, end="")
    if getattr(a, "save", False):
        save_report(text)


def save_report(text: str) -> None:
    """Team repo: keep this week's cross-project status in reports/ (one file per ISO week, latest wins)."""
    if not is_team():
        die("--save works in a team repo only (aiw init) — the template keeps no reports")
    year, week, _ = dt.date.today().isocalendar()
    REPORTS.mkdir(exist_ok=True)
    out = REPORTS / f"status-{year}-W{week:02d}.md"
    clean = re.sub(r"⚠ missing: [^|]*", "⚠ missing on this machine", text)          # no machine paths in team files
    who = git("config", "user.name", cwd=HUB) or "someone"
    team = json.loads(TEAM_FILE.read_text(encoding="utf-8"))["name"]
    out.write_text(f"---\ntitle: {team} status {year}-W{week:02d}\nupdated: {dt.date.today().isoformat()}\nauthor: {who} (+ aiw)\n---\n"
                   + clean.replace("# Hub status", f"# {team} — status", 1), encoding="utf-8")
    print(f"saved {out.relative_to(HUB)} — share with: aiw share")


def kb_status() -> dict:
    kb = kb_root()
    if not kb:
        return {}
    pdir = kb / "projects"
    gen = re.search(r"^generated:\s*'?([\d-]+)", (kb / "index" / "projects.yaml").read_text(encoding="utf-8"), flags=re.M) \
        if (kb / "index" / "projects.yaml").is_file() else None
    return {"path": str(kb), "inside_hub": True,
            "projects": len([p for p in pdir.iterdir() if p.is_dir() and not p.name.startswith(".")]) if pdir.is_dir() else 0,
            "docs": len(list(pdir.rglob("*.md"))) if pdir.is_dir() else 0,
            "code_graphs": len(list((kb / "graph" / "code").glob("*.json"))) if (kb / "graph" / "code").is_dir() else 0,
            "index_generated": gen.group(1) if gen else "",
            "shared": is_team()}


def cmd_list(a) -> None:
    reg = registry()
    if not reg["children"]:
        print("no projects on this machine yet — aiw add --name …" + (" · aiw add --all (team's projects)" if team_projects() else ""))
    for slug, e in sorted(reg["children"].items()):
        ok = "ok" if child_path(e).is_dir() else "MISSING"
        print(f"{slug:<20} {ok:<8} {e['path']}" + (f"  (kb: {e['kb_project']})" if e.get("kb_project") else ""))
    missing = {k: v for k, v in team_projects().items() if k not in reg["children"]}
    for slug, v in sorted(missing.items()):
        print(f"{slug:<20} {'team':<8} not on this machine — " + ("aiw add --all" if v.get("remote") else "no remote recorded"))


# ---------- install ----------

def kb_dir_of(root: Path) -> Path | None:
    for cand in (root, root / "knowledge-base"):
        if (cand / "projects").is_dir() or (cand / "scripts" / "build_index.py").is_file():
            return cand
    return None


def kb_root() -> Path | None:
    """The knowledge-base folder in the hub (engine tracked, project data local)."""
    return KB_DIR if (KB_DIR / "scripts").is_dir() else None


def venv_python(kb: Path) -> Path:
    return kb / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")


def kb_python(kb: Path) -> str:
    venv = venv_python(kb)
    return str(venv) if venv.exists() else sys.executable


def venv_create_cmd(kb: Path) -> str:
    if WINDOWS:
        return f'py -3 -m venv "{kb / ".venv"}" && "{venv_python(kb)}" -m pip install -r "{kb / "requirements.txt"}"'
    return f"python3 -m venv {kb}/.venv && {kb}/.venv/bin/pip install -r {kb}/requirements.txt"


def mcp_add_cmd(kb: Path) -> str:
    return (f'claude mcp add --transport stdio kb-graph --scope user -- "{venv_python(kb)}" "{kb / "kb-mcp" / "server.py"}" '
            f'--config "{kb / "kb-mcp" / "kb-mcp.config.yaml"}"')


def find_bash() -> str:
    """bash for the workspace scripts: the system one, or Git for Windows' (never WSL's System32\\bash.exe)."""
    if not WINDOWS:
        return shutil.which("bash") or "/bin/bash"
    cands: list[Path] = []
    git_exe = shutil.which("git")
    if git_exe:
        root = Path(git_exe).resolve().parent.parent          # <Git>\cmd\git.exe or <Git>\mingw64\bin\git.exe
        for r in (root, root.parent):
            cands += [r / "bin" / "bash.exe", r / "usr" / "bin" / "bash.exe"]
    for env in ("ProgramFiles", "ProgramW6432", "LOCALAPPDATA"):
        if os.environ.get(env):
            cands += [Path(os.environ[env]) / "Git" / "bin" / "bash.exe", Path(os.environ[env]) / "Programs" / "Git" / "bin" / "bash.exe"]
    for c in cands:
        if c.is_file():
            return str(c)
    w = shutil.which("bash")
    if w and "system32" not in w.lower():
        return w
    die("bash from Git for Windows is needed for the workspace scripts — install it from https://git-scm.com/download/win")
    return ""


def run_bash(script: Path, args: list[str], cwd: Path) -> int:
    env = dict(os.environ)
    if WINDOWS:
        env["MSYS"] = "winsymlinks:nativestrict"   # real links or a clear failure, never silent copies
    return subprocess.run([find_bash(), str(script), *args], cwd=cwd, env=env).returncode


def cmd_install(a) -> None:
    slug, entry = child(a.slug)
    root = child_path(entry)
    repo = Path(a.repo).expanduser().resolve()
    rc = run_bash(root / "install.sh", [str(repo)] + (["--dry-run"] if a.dry_run else []), cwd=root)
    if rc != 0:
        die("install.sh failed", rc)
    kbp = entry.get("kb_project")
    kb = kb_root()
    if a.no_kb_pointer or not kbp or not kb:
        print("KB pointer: skipped" + ("" if kbp else " (child has no kb_project)") + ("" if kb else " (no KB linked)"))
        return
    pointer = repo / "CLAUDE.local.md"
    if pointer.exists():
        print(f"KB pointer: {pointer} exists — left unchanged")
        return
    tpl = kb / "shared" / "templates" / "claude-local-pointer.md.tpl"
    if tpl.is_file():   # the KB's own pointer template: keep only the part below the "---8<---" marker line
        body = tpl.read_text(encoding="utf-8").split("---8<---")[-1].split("\n", 1)[-1]
    else:
        body = f"## Knowledge Base — this repo belongs to project `<project-slug>`\n\nKB: {kb}\nLook up project facts in the KB first.\n"
    body = body.replace("<project-slug>", kbp)
    body = body.replace("<hub>/kb/knowledge-base", str(kb))
    body = re.sub(r"(?:/Users|/home)/[^\s`]+/knowledge-base", str(kb), body)   # older templates hold a personal path
    if a.dry_run:
        print(f"[dry-run] would write {pointer} (KB project {kbp})")
        return
    pointer.write_text(body.lstrip("\n"), encoding="utf-8")
    exclude = repo / ".git" / "info" / "exclude"
    if exclude.parent.is_dir():
        current = exclude.read_text(errors="ignore") if exclude.exists() else ""
        if "CLAUDE.local.md" not in current.split():
            with open(exclude, "a") as fh:
                fh.write("\nCLAUDE.local.md\n")
    print(f"KB pointer: wrote {pointer} (KB project {kbp}, excluded from git)")


# ---------- kb ----------

PATH_END = r"(?=[/\"'\s:,]|$)"


def repath_file(f: Path, old: str, new: str) -> bool:
    """Replace the old KB path by the new one in a text file; True when changed."""
    try:
        text = f.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return False
    out = re.sub(re.escape(old) + PATH_END, new.replace("\\", "\\\\"), text)
    if out == text:
        return False
    mode = f.stat().st_mode
    f.write_text(out, encoding="utf-8")
    f.chmod(mode)
    return True


def kb_repath(old: str, new: str) -> None:
    """After the KB moved: fix the files the KB setup generated (config, venv, code-repo pointers / hooks);
    list — never edit — the user's own Claude config that still points to the old place."""
    kb = kb_dir_of(Path(new))
    changed: list[str] = []
    if kb:
        cfg = kb / "kb-mcp" / "kb-mcp.config.yaml"
        if cfg.is_file() and repath_file(cfg, old, new):
            changed.append(str(cfg))
        venv = kb / ".venv"
        for f in list((venv / "bin").glob("*")) + list((venv / "Scripts").glob("*")) + [venv / "pyvenv.cfg"] if venv.is_dir() else []:
            if f.is_file() and not f.is_symlink() and repath_file(f, old, new):
                changed.append(str(f))
        repos = re.findall(r"^\s+[\w.-]+/[\w.-]+:\s*(\S+)", cfg.read_text(encoding="utf-8"), flags=re.M) if cfg.is_file() else []
        for r in repos:
            rp = Path(os.path.expanduser(r))
            cands = [rp / "CLAUDE.local.md"] + (list((rp / ".git" / "hooks").glob("*")) if (rp / ".git").is_dir() else [])
            for f in cands:
                if f.is_file() and repath_file(f, old, new):
                    changed.append(str(f))
    print(f"updated {len(changed)} file(s) from {old} → {new}")
    for c in changed:
        print(f"  {c}")
    home = Path.home()
    user_files = [home / ".claude.json", home / ".claude" / "settings.json", home / ".claude" / "settings.local.json",
                  home / ".claude" / "CLAUDE.md"] + list((home / ".claude" / "reference").glob("*.md")) + list((home / ".claude" / "rules").glob("*.md"))
    left = [str(f) for f in user_files if f.is_file() and old in f.read_text(errors="ignore")]
    if left:
        print("your own Claude config still points to the old path (not edited by aiw) — update it yourself:")
        for f in left:
            print(f"  {f}")
    if kb:
        print("re-register the KB MCP server (run yourself):")
        print(f"  claude mcp remove kb-graph -s user")
        print(f"  {mcp_add_cmd(kb)}")


def run_kb_tool(script: str, args: list[str]) -> None:
    kb = kb_root()
    if not kb:
        die("KB engine missing at kb/knowledge-base")
    path = kb / "scripts" / script
    if not path.is_file():
        die(f"{path} not found")
    sys.exit(subprocess.run([kb_python(kb), str(path), *args], cwd=kb).returncode)


def leak_tokens(kb: Path) -> set[str]:
    """Names that must never appear in tracked hub files: local KB project slugs, component (repo) names,
    repo owners / orgs from _meta.yaml, and project / component names from the MCP config."""
    tokens: set[str] = set()
    pdir = kb / "projects"
    for proj in (pdir.iterdir() if pdir.is_dir() else []):
        if not proj.is_dir() or proj.name.startswith("."):
            continue
        tokens.add(proj.name)
        tokens.update(c.name for c in proj.iterdir() if c.is_dir() and not c.name.startswith((".", "_")) and c.name != "decisions")
        meta = proj / "_meta.yaml"
        if meta.is_file():
            tokens.update(re.findall(r"github\.com[/:]([A-Za-z0-9_.-]+)/", meta.read_text(errors="ignore")))
    cfg = kb / "kb-mcp" / "kb-mcp.config.yaml"
    if cfg.is_file():
        for proj, comp in re.findall(r"^\s+([\w.-]+)/([\w.-]+):", cfg.read_text(errors="ignore"), flags=re.M):
            tokens.update({proj, comp})
    return {t for t in tokens if len(t) >= 4}


def kb_leaks() -> list[str]:
    """Tracked or to-be-committed hub files that mention local project data or a personal path."""
    kb = kb_root()
    tokens = leak_tokens(kb) if kb else set()
    data = tuple(f"kb/knowledge-base/{d}/" for d in KB_SHARED)
    files = [f for f in git("ls-files", "--cached", "--others", "--exclude-standard", cwd=HUB).splitlines()
             if not f.startswith(data) and f != TEAM_FILE.name and f.split("/")[0] not in TEAM_DATA]   # team data is meant to be shared in an instance
    pats = [re.compile(rf"(?<![\w.-]){re.escape(t)}(?![\w-])", re.I) for t in sorted(tokens)]
    home = re.compile(r"/(?:Users|home)/(?!<)[A-Za-z0-9._-]+/|[A-Za-z]:[\\/]+Users[\\/]+(?!<|Public\b)[A-Za-z0-9._-]+[\\/]")
    found = []
    for rel in files:
        f = HUB / rel
        if not f.is_file() or f.suffix in {".png", ".jpg", ".pdf", ".bundle"} or f.stat().st_size > 2_000_000:
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pat in pats:
            m = pat.search(text)
            if m:
                found.append(f"{rel}: '{m.group(0)}'")
                break
        m = home.search(text)
        if m:
            found.append(f"{rel}: personal path '{m.group(0)}'")
    return found


def kb_init() -> None:
    kb = kb_root()
    if not kb:
        die("KB engine missing at kb/knowledge-base — is this the team-ai-workspace hub?")
    for d in ["projects", "graph/code", "_imports/raw", "_imports/converted"]:
        (kb / d).mkdir(parents=True, exist_ok=True)
    cfg, example = kb / "kb-mcp" / "kb-mcp.config.yaml", kb / "kb-mcp" / "kb-mcp.config.yaml.example"
    if not cfg.exists() and example.exists():
        text = re.sub(r"(?m)^kb_root:.*$", f"kb_root: {kb}", example.read_text(encoding="utf-8"))
        text = re.sub(r"(?ms)^repos:.*", "repos: {}   # <project>/<component>: ~/path/to/local/checkout\n", text)
        cfg.write_text(text, encoding="utf-8")
        print(f"wrote {cfg} (kb_root = {kb}, no repos yet)")
    mcp = KB_LINK / ".mcp.json"
    if not mcp.exists() and (KB_LINK / ".mcp.json.example").exists():
        mcp.write_text((KB_LINK / ".mcp.json.example").read_text().replace("<hub>", str(HUB)))
    print(f"knowledge folders ready in {kb}" + (" (shared in the team repo: aiw share)" if is_team() else " (template: never committed)")
          + ". Run yourself (network / your Claude config):")
    if not (kb / ".venv").exists():
        print(f"  {venv_create_cmd(kb)}")
    print(f"  {mcp_add_cmd(kb)}")


def kb_import(src_arg: str) -> None:
    """Copy project data (never engine files) from an older standalone KB checkout into the hub KB."""
    kb = kb_root()
    given = kb_dir_of(Path(src_arg).expanduser().absolute())
    src = kb_dir_of(Path(src_arg).expanduser().resolve())
    if not kb or not src or src.resolve() == kb.resolve():
        die("usage: aiw import <path to an old KB checkout> (its knowledge-base/ must hold projects/)")
    copied = skipped = 0
    for d in ["projects", "graph/code", "_imports"]:
        for f in sorted((src / d).rglob("*")) if (src / d).is_dir() else []:
            if not f.is_file() or f.name == ".DS_Store":
                continue
            dest = kb / d / f.relative_to(src / d)
            if dest.exists():
                skipped += dest.read_bytes() != f.read_bytes()
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest); copied += 1
    cfg = kb / "kb-mcp" / "kb-mcp.config.yaml"
    if not cfg.exists() and (src / "kb-mcp" / "kb-mcp.config.yaml").is_file():
        shutil.copy2(src / "kb-mcp" / "kb-mcp.config.yaml", cfg)
        for old in dict.fromkeys([str(given or src), str(src)]):     # /var vs /private/var style spellings
            repath_file(cfg, old, str(kb))
    print(f"imported {copied} data file(s) from {src} into {kb}" + (f"; {skipped} differing file(s) already here were kept" if skipped else "")
          + ". Local only — nothing is committed. Next: aiw build && aiw refresh")


TEAM_MD_TEMPLATE = """# <TEAM> — team

> Team repo made from the aiw template on <DATE>. Who is in the team, what they do, which projects they work on.
> Each project's own `TEAM.md` (in its workspace) holds the project-specific detail (hot files, git aliases, rules).
> Projects of the team: `projects.json` (written by `aiw add`) · status: `aiw status` · saved reports: `reports/`.

## Members

| Name | Git username | Role | Projects | Contact when |
|---|---|---|---|---|
| <name> | `<git config user.name>` | <Tech Lead / Dev / QA / CTL / PM> | <project names> | <…> |

## How the team works

- New member: `git clone <team repo> && bin/aiw init && bin/aiw add --all`, then `aiw <project> install <code repo>`.
- Knowledge and team files (this file, `projects.json`, `reports/`, knowledge data): change, then `aiw share`.
- Weekly: `aiw status --save` writes `reports/status-<year>-W<week>.md`; `aiw share`.
- Approvers of hard gates per project: that project's `TEAM.md` (Tech Lead, reviewer, CTL / PM).
"""


def cmd_team(a) -> None:
    if is_team():
        die(f"already a team instance ({json.loads(TEAM_FILE.read_text())['name']})")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,40}", a.name):
        die("--name: letters, digits, space, . _ -")
    origin = git("remote", "get-url", "origin", cwd=HUB)
    upstream = a.upstream or origin
    if a.remote and a.remote == upstream:
        die("--remote must be the team's repo, not the tool repo (upstream)")
    save_json(TEAM_FILE, {"name": a.name, "created": dt.date.today().isoformat(), "upstream": upstream or "",
                          "shared": [f"kb/knowledge-base/{d}" for d in KB_SHARED]})
    removed = [str(x.relative_to(HUB)) for x in sentinels() if x.is_file()]
    for x in sentinels():
        x.unlink(missing_ok=True)
    if origin and origin != a.remote:
        if not git("remote", "get-url", "upstream", cwd=HUB):
            git("remote", "rename", "origin", "upstream", cwd=HUB, check=True)
        else:
            git("remote", "remove", "origin", cwd=HUB)
    if a.remote:
        git("remote", "add", "origin", a.remote, cwd=HUB, check=True)
    if not TEAM_MD.exists():
        TEAM_MD.write_text(TEAM_MD_TEMPLATE.replace("<TEAM>", a.name).replace("<DATE>", dt.date.today().isoformat()), encoding="utf-8")
    if not PROJECTS_FILE.exists():
        save_json(PROJECTS_FILE, {"projects": {}})
    print(f"team instance '{a.name}': KB data folders are now shared ({', '.join(removed) or 'already open'} removed); "
          f"origin = {a.remote or '(none yet)'}, upstream = {upstream or '(none)'}")
    print("next (yourself): fill TEAM.md · aiw import <old KB checkout> (if any) · git add -A && git commit -m 'team: init' "
          "&& git push -u origin main · teammates: git clone <team repo> && bin/aiw init && bin/aiw add --all")


def cmd_upgrade(a) -> None:
    if not is_team():
        die("this is the tool repo itself (upstream): update it with a normal git pull")
    if not git("remote", "get-url", "upstream", cwd=HUB):
        die("no 'upstream' remote — git remote add upstream <tool repo url>")
    print("bring tool updates into this team repo (run yourself, then aiw sync for every project):")
    print("  git fetch upstream && git merge upstream/main")
    print("  python3 -m unittest discover -s tests && aiw doctor && aiw sync --dry-run")


def kb_share(a) -> None:
    if not is_team():
        die("aiw share works in a team repo only — this is the template, where team data is never committed (aiw init)")
    paths = [f"kb/knowledge-base/{d}" for d in KB_SHARED if (KB_DIR / d).exists()] + [n for n in TEAM_DATA if (HUB / n).exists()]
    git("add", "-A", "--", *paths, cwd=HUB, check=True)
    staged = [l for l in git("diff", "--cached", "--name-only", "--", *paths, cwd=HUB).splitlines() if l]
    if not staged:
        print("team data: nothing new to share")
        return
    print(f"team data (knowledge, projects, TEAM.md, reports): {len(staged)} changed file(s)")
    for f in staged[:20]:
        print(f"  {f}")
    if a.dry_run:
        git("reset", "-q", "--", *staged, cwd=HUB)
        print("(dry run — nothing committed)")
        return
    who = git("config", "user.name", cwd=HUB) or "someone"
    git("commit", "-q", "-m", f"team: share data {dt.date.today().isoformat()} ({who})", "--", *staged, cwd=HUB, check=True)
    print("committed (team data only).")
    if a.no_push or not git("remote", "get-url", "origin", cwd=HUB):
        print("not pushed — git push when ready")
        return
    if git("rev-parse", "--abbrev-ref", "@{u}", cwd=HUB):
        r = subprocess.run(["git", "pull", "--rebase", "-q"], cwd=HUB, capture_output=True, text=True)
        if r.returncode != 0:
            die(f"pull --rebase failed (resolve, then git push): {r.stderr.strip()}")
    r = subprocess.run(["git", "push", "-q", "origin", "HEAD"], cwd=HUB, capture_output=True, text=True)
    print("pushed to origin." if r.returncode == 0 else f"push failed: {r.stderr.strip()}")


def cmd_kb(a) -> None:
    if a.kb_cmd == "share":
        return kb_share(a)
    if a.kb_cmd == "init":
        kb_init()
    elif a.kb_cmd == "import":
        kb_import(a.path)
    elif a.kb_cmd == "leaks":
        found = kb_leaks()
        for f in found:
            print(f"LEAK {f}")
        print(f"{len(found)} leak(s) — tracked hub files must not name local projects, repos, orgs or personal paths"
              if found else "no leaks: tracked hub files name no local project, repo, org or personal path")
        sys.exit(1 if found else 0)
    elif a.kb_cmd == "repath":
        if not kb_root():
            die("no KB engine in the hub")
        kb_repath(a.old, str(KB_LINK))
    elif a.kb_cmd == "refresh":
        run_kb_tool("kb_refresh.py", a.args)
    elif a.kb_cmd == "build":
        run_kb_tool("build_index.py", a.args)
    elif a.kb_cmd == "viewer":
        run_kb_tool("kb_viewer.py", a.args)
    elif a.kb_cmd == "test":
        kb = kb_root()
        if not kb:
            die("no KB in the hub")
        sys.exit(subprocess.run([kb_python(kb), "-m", "pytest", "-q", "tests"], cwd=kb).returncode)
    elif a.kb_cmd == "mcp":
        kb = kb_root()
        if not kb:
            die("no KB in the hub")
        print(mcp_add_cmd(kb))
        print(f"other AI tools: register a stdio MCP server named kb-graph\n  command: {venv_python(kb)}\n  args:    "
              f"{kb / 'kb-mcp' / 'server.py'} --config {kb / 'kb-mcp' / 'kb-mcp.config.yaml'}")
        print(f"(other clients: {kb}/kb-mcp/clients.md)")
    elif a.kb_cmd == "status":
        kb = kb_root()
        if not kb:
            print("KB: engine missing")
            return
        projects = sorted(p.name for p in (kb / "projects").iterdir() if p.is_dir() and not p.name.startswith("."))
        mapped = {e.get("kb_project"): s for s, e in registry()["children"].items() if e.get("kb_project")}
        print(f"KB: {kb} ({len(projects)} projects, commit {git('rev-parse', '--short', 'HEAD', cwd=kb) or '?'})")
        for p in projects:
            print(f"  {p:<22} {'→ child ' + mapped[p] if p in mapped else ''}")
    elif a.kb_cmd == "export":
        kb_export(a)
    elif a.kb_cmd == "candidates":
        kb_candidates(a)


EXPORT_EXT = {".md", ".yaml", ".yml", ".csv", ".json"}


def kb_export(a) -> None:
    """Copy ONLY projects/<kb_project>/ of the KB into the child (read-only mirror for teammates without the KB)."""
    slug, entry = child(a.slug)
    root = child_path(entry)
    kbp = entry.get("kb_project")
    kb = kb_root()
    if not kbp or not kb:
        die("needs KB data (aiw init / import) and a kb_project on the child")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", kbp) or kbp.startswith("."):
        die(f"bad kb_project '{kbp}'")
    src = (kb / "projects" / kbp).resolve()
    if not src.is_dir() or (kb / "projects").resolve() not in src.parents:
        die(f"KB has no project '{kbp}'")
    dest = root / "overlay" / ".ai" / "context" / "kb"
    files = {}
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if not p.is_file() or p.suffix.lower() not in EXPORT_EXT or any(part.startswith(("_imports", ".")) for part in rel.parts):
            continue
        if p.resolve() != p and src not in p.resolve().parents:
            continue                       # symlink leaving the project folder
        text = p.read_text(encoding="utf-8", errors="replace")
        hits = [pat for pat in SECRET_PATTERNS if re.search(pat, text)]
        if hits:
            die(f"refusing to export: {p} matches a secret pattern ({hits[0]}) — fix it in the KB first", 1)
        files[rel.as_posix()] = text
    old = load_json(dest / ".export.json", {}).get("files", [])
    removed = [f for f in old if f not in files]
    print(f"KB export {kbp} → {dest}: {len(files)} file(s), {len(removed)} removed since last export")
    for f in sorted(files):
        print(f"  {f}")
    if a.dry_run:
        return
    for f in removed:
        (dest / f).unlink(missing_ok=True)
    for f, text in files.items():
        write_file(dest / f, text.encode("utf-8"))
    commit = git("rev-parse", "--short", "HEAD", cwd=kb) or "?"
    (dest / "README.md").write_text(
        f"# Project knowledge — `{kbp}` (read-only mirror)\n\n"
        f"> Exported from the hub knowledge base (`projects/{kbp}/` only, KB commit `{commit}`, {dt.date.today().isoformat()}) "
        f"by `aiw kb export {slug}`. **Do not edit here** — changes go into the KB, then export again. "
        "Teammates without the KB read project facts here; facts keep the KB's `verification.status`.\n", encoding="utf-8")
    save_json(dest / ".export.json", {"kb_project": kbp, "kb_commit": commit, "date": dt.date.today().isoformat(),
                                      "files": sorted(files)})
    print(f"done. Commit and share the child yourself (scripts/share.sh). Only project '{kbp}' was exported.")


def kb_candidates(a) -> None:
    """Child → KB: list knowledge produced in the child that may belong in the KB (report only)."""
    slug, entry = child(a.slug)
    root = child_path(entry)
    ai = root / "overlay" / ".ai"
    since = a.since or load_json(ai / "context" / "kb" / ".export.json", {}).get("date") or \
        (dt.date.today() - dt.timedelta(days=30)).isoformat()
    print(f"KB candidates from '{slug}' since {since} (target KB project: {entry.get('kb_project') or '—'})")
    found = 0
    adrs = sorted((ai / "decisions").glob("*.md")) + sorted((ai / "knowledge").glob("**/decisions/*.md"))  # old + new layout
    for p in adrs:
        if "template" in p.name:
            continue
        mtime = dt.date.fromtimestamp(p.stat().st_mtime).isoformat()
        if mtime >= since:
            title = next((l[2:].strip() for l in p.read_text(encoding="utf-8").splitlines() if l.startswith("# ")), p.stem)
            print(f"  [ADR]    {p.relative_to(root)} — {title}"); found += 1
    for p in sorted((ai / "features").glob("*/RETRO.md")) if (ai / "features").is_dir() else []:
        text = p.read_text(encoding="utf-8")
        m = re.search(r"^## \d*\.?\s*Knowledge updates.*?$(.*?)(?=^## |\Z)", text, flags=re.M | re.S)
        for line in (m.group(1) if m else "").splitlines():
            if re.match(r"^\s*- \[(system|business)\]", line):
                print(f"  [RETRO]  {p.relative_to(root)}: {line.strip()}"); found += 1
    facts = ai / "memory" / "facts.md"
    for line in facts.read_text(encoding="utf-8").splitlines() if facts.is_file() else []:
        m = re.match(r"^- \[(\d{4}-\d{2}-\d{2})\]", line)
        if m and m.group(1) >= since:
            print(f"  [FACT]   {line[:160]}"); found += 1
    docs = sorted((ai / "context" / "03-project").glob("*.md")) + [
        d for d in sorted((ai / "knowledge").rglob("*.md")) if "decisions" not in d.parts and "_imports" not in d.parts]
    for p in docs:
        if dt.date.fromtimestamp(p.stat().st_mtime).isoformat() >= since:
            print(f"  [CONTEXT] {p.relative_to(root)} changed"); found += 1
    print(f"{found} candidate(s). Distil them into the KB with its own rules (KB AGENTS.md: frontmatter, ADR template, "
          "build_index.py must pass, no secrets, no commit by the AI) — /hub-kb in a hub session." if found else "nothing new.")


# ---------- migrate: old workspace layout → .ai/knowledge/ (Phase 1, one time per workspace) ----------

MIGRATE_DOCS = [("context/03-project/architecture.md", "{c}/architecture.md", "architecture"),
                ("context/03-project/codebase-map.md", "{c}/codebase-map.md", "codebase-map"),
                ("context/02-team/tech-stack.md", "{c}/tech-stack.md", "tech-stack"),
                ("context/03-project/domain.md", "domain.md", "domain")]
MIGRATE_SEED = ["knowledge/_meta.yaml", "knowledge/vocabulary.local.yaml", "knowledge/_imports/_sources.md"]
# Seed documents whose links to the old paths are rewritten (relative to overlay/.ai; ../AGENTS.md = overlay/AGENTS.md).
# Never: features/, tasks/*/progress.md, memory/, status/, context/kb/.
MIGRATE_REWRITE = ["INDEX.md", "TEAM.md", "rules.md", "tasks/*/plan.md", "playbooks/*.md", "governance/*.md", "retros/*.md",
                   "context/01-org/*.md", "context/02-team/*.md", "context/03-project/*.md", "../AGENTS.md"]
ADR_STATUS = {"proposed", "accepted", "rejected", "deprecated", "superseded"}


def load_child_know(root: Path):
    """The child's own know.py as a module (its YAML subset parser decides what is valid there)."""
    import importlib.util
    path = root / "overlay" / ".ai" / "scripts" / "know.py"
    spec = importlib.util.spec_from_file_location("child_know", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def old_frontmatter(text: str) -> tuple[list[tuple[str, list[str]]], str]:
    """Top-level 'key: value' entries (with their indented continuation lines) and the body."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return [], text
    end = next((k for k in range(1, len(lines)) if lines[k].strip() in ("---", "...")), None)
    if end is None:
        return [], text
    entries: list[tuple[str, list[str]]] = []
    for line in lines[1:end]:
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:(.*)$", line)
        if m and not line[0].isspace():
            entries.append((m.group(1), [line]))
        elif entries:
            entries[-1][1].append(line)
    return entries, "\n".join(lines[end + 1:])


def raw_value(entries: list, key: str) -> str | None:
    for k, ls in entries:
        if k == key:
            return ls[0].split(":", 1)[1].split(" #")[0].strip()
    return None


def yaml_title(know, raw: str) -> str:
    """Keep a title that already parses as YAML; quote one that does not (old titles often hold ': ')."""
    try:
        if isinstance(know.parse_yaml(f"t: {raw}"), dict):
            return raw
    except know.YamlError:
        pass
    return know.yaml_value(raw.strip("\"'"))


def tldr(body: str) -> str | None:
    m = re.search(r"^\*\*TL;DR:\*\*\s*(.+)$", body, flags=re.M)
    text = m.group(1).strip() if m else ""
    return None if not text or re.search(r"<[^>]+>|\[[A-Z][^\]]*\]|TODO", text) else text


def migrated_doc(know, text: str, component: str, scope: str, fallback_title: str) -> str:
    entries, body = old_frontmatter(text)
    title = yaml_title(know, raw_value(entries, "title") or fallback_title)
    updated = raw_value(entries, "updated") or ""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", updated):
        updated = dt.date.today().isoformat()
    summary = tldr(body)
    fm = [f"title: {title}", f"component: {component}", f"scope: {scope}",
          f"summary: {know.yaml_value(summary) if summary else 'TODO'}", f"updated: {updated}"]
    for k, ls in entries:
        if k not in {"title", "component", "scope", "summary", "updated", "status"}:
            fm += ls
    if not any(k == "verification" for k, _ in entries):
        fm += ["verification:", "  status: unverified"]
    return "---\n" + "\n".join(fm) + "\n---\n" + body


def migrated_adr(know, text: str, fallback_title: str) -> tuple[str, list[str]]:
    entries, body = old_frontmatter(text)
    notes = []
    title = yaml_title(know, raw_value(entries, "title") or fallback_title)
    summary = tldr(body)
    m = re.search(r"\*\*Date:\*\*\s*(\d{4}-\d{2}-\d{2})", body)
    date = m.group(1) if m else raw_value(entries, "updated") or ""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        date = dt.date.today().isoformat()
    m = re.search(r"\*\*Status:\*\*\s*([A-Za-z]+)", body)
    status = (m.group(1).lower() if m else "") or (raw_value(entries, "status") or "").lower()
    if status == "active":
        status = "accepted"
    if status not in ADR_STATUS:
        notes.append(f"status '{status or '?'}' unknown → proposed")
        status = "proposed"
    fm = [f"title: {title}", f"date: {date}",
          f"status: {status}", "type: architecture   # review: architecture | incident-fix | cicd | dependency | security | process",
          f"summary: {know.yaml_value(summary) if summary else 'TODO'}",
          "affects: []   # review: components this decision touches ([] for process decisions)"]
    for k, ls in entries:
        if k not in {"title", "date", "status", "type", "summary", "affects", "updated"}:
            fm += ls
    return "---\n" + "\n".join(fm) + "\n---\n" + body, notes


def rewrite_links(text: str, comp: str) -> str:
    text = re.sub(r"context/03-project/(architecture|codebase-map)\.md", rf"knowledge/{comp}/\1.md", text)
    text = text.replace("context/02-team/tech-stack.md", f"knowledge/{comp}/tech-stack.md")
    text = text.replace("context/03-project/domain.md", "knowledge/domain.md")
    text = re.sub(r"(\.ai/|\$AI/|`)decisions/", r"\1knowledge/decisions/", text)
    return text


def cmd_migrate(slug: str, entry: dict, dry_run: bool) -> None:
    root = child_path(entry)
    ai = root / "overlay" / ".ai"
    if not (ai / "scripts" / "know.py").is_file() or not (ai / "knowledge" / "README.md").is_file():
        die(f"{slug}: knowledge tooling missing — run 'aiw {slug} sync' first (it brings know.py, knowledge/README.md, vocabulary)")
    if (root / ".git").exists():
        dirty = git("status", "--porcelain", "--", "overlay/.ai", "overlay/AGENTS.md", cwd=root)
        if dirty:
            die(f"{slug}: uncommitted changes in overlay/.ai — commit or share them first, so the migration is its own diff:\n"
                + "\n".join("  " + l for l in dirty.splitlines()[:10]) + f"\n  (git -C {root} status)", 1)
    else:
        print(f"note: {root} is not a git repo — there will be no diff to review")
    cfg = load_json(root / ".aiw" / "config.json", None)
    if not cfg:
        die(f"{slug}: no .aiw/config.json — aiw adopt it first")
    values = config_values(cfg)
    comp = values["CODE_REPO"]
    know = load_child_know(root)
    tpl = render(values)
    writes: dict[Path, str] = {}
    deletes: list[Path] = []
    report: list[str] = []
    for rel in MIGRATE_SEED:
        if not (ai / rel).exists():
            writes[ai / rel] = tpl[f"overlay/.ai/{rel}"].decode("utf-8")
            report.append(f"create   overlay/.ai/{rel}")
    for src_rel, dst_rel, scope in MIGRATE_DOCS:
        src, dst = ai / src_rel, ai / "knowledge" / dst_rel.format(c=comp)
        if not src.is_file():
            continue
        if dst.exists():
            report.append(f"skip     overlay/.ai/{src_rel} — {dst.relative_to(root)} already exists (merge by hand)")
            continue
        component = "project" if "/" not in dst_rel else comp
        writes[dst] = rewrite_links(migrated_doc(know, src.read_text(encoding="utf-8"), component, scope, src.stem), comp)
        deletes.append(src)
        report.append(f"move     overlay/.ai/{src_rel} → {dst.relative_to(root)}")
    adr_notes = []
    for src in sorted((ai / "decisions").glob("*.md")) if (ai / "decisions").is_dir() else []:
        if "template" in src.name:
            deletes.append(src)
            report.append(f"remove   {src.relative_to(root)} (the ADR template is now templates/knowledge/adr.md)")
            continue
        dst = ai / "knowledge" / "decisions" / src.name
        if dst.exists():
            report.append(f"skip     {src.relative_to(root)} — {dst.relative_to(root)} already exists")
            continue
        text, notes = migrated_adr(know, src.read_text(encoding="utf-8"), src.stem)
        writes[dst] = rewrite_links(text, comp)
        deletes.append(src)
        report.append(f"move     {src.relative_to(root)} → {dst.relative_to(root)}")
        adr_notes.append(f"{dst.relative_to(root)}: check type + affects" + (f"; {'; '.join(notes)}" if notes else ""))
    targets = sorted({p for pat in MIGRATE_REWRITE for p in ai.glob(pat) if p.is_file()} - set(deletes))
    for p in targets:
        old = writes.get(p) or p.read_text(encoding="utf-8")
        new = rewrite_links(old, comp)
        if p.name == "INDEX.md" and p.parent == ai:
            new = "\n".join(l for l in new.split("\n") if "decisions/adr-0000-template.md" not in l)
            if "## Knowledge" not in new:
                section = re.search(r"^## Knowledge.*?(?=^## |\Z)", tpl["overlay/.ai/INDEX.md"].decode("utf-8"), flags=re.M | re.S)
                if section:
                    at = new.find("\n## Working tools")
                    block = section.group(0).rstrip("\n") + "\n"
                    new = new[:at + 1] + block + "\n" + new[at + 1:] if at >= 0 else new.rstrip("\n") + "\n\n" + block
        if new != old:
            writes[p] = new
            shown = Path(os.path.normpath(p)).relative_to(root)
            report.append(f"rewrite  {shown} (links to the new paths"
                          + (" + Knowledge section" if p.name == "INDEX.md" and "## Knowledge" not in old else "") + ")")
    if not writes and not deletes:
        print(f"{slug}: nothing to migrate — knowledge layout already in place")
        return
    print(f"{slug}: migrate to .ai/knowledge/ (component '{comp}')" + (" — dry run, nothing changed" if dry_run else ""))
    for line in report:
        print("  " + line)
    if dry_run:
        return
    for p, text in writes.items():
        write_file(p, text.encode("utf-8"))
    for p in deletes:
        p.unlink()
    if (ai / "decisions").is_dir() and not any((ai / "decisions").iterdir()):
        (ai / "decisions").rmdir()
    print("\nTo do by hand:")
    print("  - fill every 'summary: TODO' (1–2 sentences — the index shows it instead of the file)")
    for n in adr_notes:
        print(f"  - {n}")
    print("  - compare TEAM.md §5 and AGENTS.md with the template's knowledge lookup rule (template/overlay/.ai/TEAM.md §5,"
          " template/overlay/AGENTS.md) — seed files are never synced")
    print(f"  - review the diff, then commit / share it yourself (git -C {root} status)\n")
    r = subprocess.run([sys.executable, str(ai / "scripts" / "know.py"), "check"], capture_output=True, text=True)
    print(r.stdout, end="")


# ---------- doctor ----------

def cmd_doctor(a) -> None:
    ok = lambda m: print(f"OK   {m}")
    bad = []
    warn = lambda m: print(f"WARN {m}")
    print(f"hub: {HUB} (template {template_version()}) — " + (f"team instance '{json.loads(TEAM_FILE.read_text())['name']}'" if is_team() else "tool repo (upstream)"))
    ok(f"python {sys.version.split()[0]}") if sys.version_info >= (3, 8) else bad.append("python >= 3.8 needed")
    ok("template present") if (TEMPLATE / "init.sh").exists() or (TEMPLATE / "install.sh").exists() else bad.append("template/ missing")
    ok("managed file list present") if MANAGED_LIST.is_file() else bad.append("template/.aiw-managed missing")
    ignored = git("check-ignore", "hub/registry.json", "workspaces/x", cwd=HUB).splitlines()
    ok("registry, workspaces/ are gitignored") if len(ignored) == 2 else bad.append("hub/registry.json or workspaces/ not gitignored — machine / client data could be committed")
    reg = registry()
    for slug, e in sorted(reg["children"].items()):
        p = child_path(e)
        if not p.is_dir():
            bad.append(f"child {slug}: {p} missing")
        elif not (p / ".aiw" / "config.json").is_file():
            bad.append(f"child {slug}: no .aiw/config.json")
        else:
            ok(f"child {slug}: {p}")
    kb = kb_root()
    if not kb:
        bad.append("KB engine missing at kb/knowledge-base")
    else:
        ok(f"KB engine: {kb}")
        local_only = git("check-ignore", "kb/knowledge-base/index/x", "kb/knowledge-base/kb-mcp/kb-mcp.config.yaml", cwd=HUB).splitlines()
        ok("KB index + MCP config are gitignored") if len(local_only) == 2 else bad.append("KB index or MCP config not gitignored")
        shared = git("check-ignore", *[f"kb/knowledge-base/{d}/x" for d in KB_SHARED], cwd=HUB).splitlines()
        if is_team():
            team = json.loads(TEAM_FILE.read_text())
            ok(f"team instance '{team['name']}': KB data shared in this repo") if not shared else \
                bad.append(f"team instance but KB data still ignored ({', '.join(shared)}) — delete the data folders' .gitignore")
            ok("upstream remote set (aiw upgrade)") if git("remote", "get-url", "upstream", cwd=HUB) else warn("no 'upstream' remote — tool updates cannot be pulled")
            missing = sorted(k for k in team_projects() if k not in registry()["children"])
            ok(f"team projects: {len(team_projects())} in projects.json" + (f", not on this machine: {', '.join(missing)} (aiw add --all)" if missing else ""))
            ok("TEAM.md present") if TEAM_MD.is_file() else warn("no TEAM.md — the team has no member list")
        else:
            stray = [n for n in TEAM_DATA if (HUB / n).exists()]
            if stray:
                bad.append(f"template holds team files ({', '.join(stray)}) — they belong in a team repo only")
            ok("tool repo: KB project data is gitignored (never committed here)") if len(shared) == len(KB_SHARED) else \
                bad.append("tool repo but KB data folders are not ignored — restore their .gitignore (or run aiw init for a team instance)")
        if not (kb / "projects").is_dir():
            warn("no KB data yet — aiw init (or aiw import <old-kb>)")
        leaks = kb_leaks()
        ok("no leaks in tracked files (aiw leaks)") if not leaks else bad.append(f"{len(leaks)} tracked file(s) name local projects / personal paths — aiw leaks")
        cfg = kb / "kb-mcp" / "kb-mcp.config.yaml"
        m = re.search(r"(?m)^kb_root:\s*(\S+)", cfg.read_text(encoding="utf-8")) if cfg.is_file() else None
        if not m:
            warn("KB MCP config missing — aiw init")
        elif Path(os.path.expanduser(m.group(1))).resolve() != kb.resolve():
            bad.append(f"KB MCP config kb_root = {m.group(1)}, KB is at {kb} — aiw repath --from {m.group(1).rsplit('/knowledge-base', 1)[0]}")
        else:
            ok("KB MCP config points to this KB")
        ok("KB venv present") if venv_python(kb).exists() else warn("KB venv missing — aiw init prints the command")
        cj = Path.home() / ".claude.json"
        if cj.is_file() and "kb-graph" in cj.read_text(errors="ignore") and str(kb / "kb-mcp" / "server.py") not in cj.read_text(errors="ignore"):
            warn("MCP kb-graph is registered with another path — print the command: aiw mcp")
    for b in bad:
        print(f"FAIL {b}")
    print(f"result: {len(bad)} fail")
    sys.exit(1 if bad else 0)


# ---------- main ----------

def add_vars(s) -> None:
    s.add_argument("--project", required=True); s.add_argument("--code-repo", required=True)
    s.add_argument("--prefix", default="pj"); s.add_argument("--track", default="main")
    s.add_argument("--base-branch", default="main"); s.add_argument("--ws-branch", default="main")
    s.add_argument("--remote", default=""); s.add_argument("--kb-project", default="")


TOP = {"cli", "init", "add", "list", "status", "sync", "share", "refresh", "build", "viewer", "test", "mcp", "import", "leaks",
       "repath", "upgrade", "doctor", "help", "new", "clone", "adopt", "install", "kb", "team"}


def cmd_cli(a) -> None:
    """Make `aiw` callable from anywhere on this machine (same command on macOS, Linux and Windows)."""
    bindir = HUB / "bin"
    if WINDOWS:
        print("aiw on Windows: bin\\aiw.cmd (cmd, PowerShell) and bin/aiw (Git Bash). Add this folder to your user PATH (run yourself):")
        print(f'  powershell -NoProfile -Command "[Environment]::SetEnvironmentVariable(\'Path\', [Environment]::GetEnvironmentVariable(\'Path\', \'User\') + \';{bindir}\', \'User\')"')
        print("then open a new terminal and run: aiw help")
        return
    target = Path(os.path.expanduser(a.dir or "~/.local/bin"))
    target.mkdir(parents=True, exist_ok=True)
    link = target / "aiw"
    if link.is_symlink() or link.exists():
        if link.resolve() == (bindir / "aiw").resolve():
            print(f"{link} already points to this aiw")
        else:
            die(f"{link} exists and points elsewhere ({link.resolve()}) — remove it or use --dir")
    else:
        link.symlink_to(bindir / "aiw")
        print(f"linked {link} → {bindir / 'aiw'}")
    if str(target) not in os.environ.get("PATH", "").split(os.pathsep):
        print(f"{target} is not on PATH — add to your shell profile: export PATH=\"{target}:$PATH\"")
    print("aiw finds the team folder from the current directory, so one link serves every team repo on this machine.")


def cmd_init(a) -> None:
    if not is_team():
        if not a.name:
            die("aiw init --name <team> [--remote <team repo url>] — makes this clone of the aiw template your team's repo")
        cmd_team(argparse.Namespace(name=a.name, remote=a.remote, upstream=a.upstream))
    elif a.name and a.name != json.loads(TEAM_FILE.read_text())["name"]:
        die(f"this is already team '{json.loads(TEAM_FILE.read_text())['name']}'s repo")
    else:
        print(f"team '{json.loads(TEAM_FILE.read_text())['name']}': setting up this machine")
    kb_init()


def remote_has_workspace(url: str) -> bool:
    """True when the remote already has branches (a teammate's workspace to clone); False for an empty repo."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        r = subprocess.run(["git", "ls-remote", "--heads", url], capture_output=True, text=True, env=env, timeout=30)
    except subprocess.TimeoutExpired:
        die(f"cannot reach {url} (timeout)")
    if r.returncode != 0:
        die(f"cannot reach {url}: {r.stderr.strip() or 'git ls-remote failed'} — check the URL / access, or add --path for a local one")
    return bool(r.stdout.strip())


def add_all() -> None:
    """Clone every project of the team (projects.json) that is not on this machine yet."""
    if not is_team():
        die("aiw add --all works in a team repo (projects.json) — aiw init first")
    reg = registry()["children"]
    todo = {k: v for k, v in team_projects().items() if k not in reg}
    if not todo:
        print("every team project is already on this machine" if team_projects() else "projects.json lists no project yet")
        return
    for slug, v in sorted(todo.items()):
        if not v.get("remote"):
            print(f"skip {slug}: no remote recorded (ask {v.get('added_by') or 'its owner'} to run: aiw {slug} remote <url>)")
            continue
        cmd_clone(argparse.Namespace(url=v["remote"], slug=slug, path=None))


def cmd_add(a) -> None:
    if a.all:
        return add_all()
    if not a.name:
        die("aiw add --name <project> [--remote <url>] [--path <dir>]  ·  aiw add --all (team's projects)")
    slug = a.name
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug) or slug in TOP:
        die(f"--name '{slug}': lowercase letters, digits, dash, and not one of aiw's commands ({', '.join(sorted(TOP - {'kb', 'team'}))})")
    kb = kb_root()
    kbp = a.kb_project if a.kb_project is not None else (slug if kb and (kb / "projects" / slug).is_dir() else "")
    vars_ns = dict(project=a.project or slug, code_repo=a.code_repo or slug, prefix=a.prefix, track=a.track,
                   base_branch=a.base_branch, ws_branch=a.ws_branch, remote=a.remote, kb_project=kbp)
    if a.path:
        cmd_adopt(argparse.Namespace(path=a.path, slug=slug, force=False, **vars_ns))
    elif a.remote and remote_has_workspace(a.remote):
        cmd_clone(argparse.Namespace(url=a.remote, slug=slug, path=None))
    else:
        cmd_new(argparse.Namespace(slug=slug, path=None, git=True, **vars_ns))
    record_project(slug, child_path(registry()["children"][slug]))
    print(f"use it with: aiw {slug} status · aiw {slug} flow board · aiw {slug} install <code repo>")


def project_status(slug: str, entry: dict) -> None:
    s = child_status(slug, entry, template_version())
    root = child_path(entry)
    if not s["exists"]:
        die(f"{slug}: folder missing ({root})")
    git_line = "no git"
    if "branch" in s:
        git_line = f"{s['branch']} · {s['dirty']} changed" + (f" · ↑{s['ahead']} ↓{s['behind']}" if s.get("ahead") is not None
                                                             else (" · local only" if not s.get("remote") else ""))
    print(f"# {slug} — {root}")
    print(f"git: {git_line}" + (f" · remote {s['remote']}" if s.get("remote") else ""))
    print(f"template: {'current' if s['template_current'] else 'behind (aiw ' + slug + ' sync)'} ({s['template']})"
          + (f" · {len(s['aiw_new'])} .aiw-new to merge" if s["aiw_new"] else ""))
    print(f"knowledge: {knowledge_cell(s['knowledge'], slug)}" + (f" · KB project {s['kb_project']}" if s["kb_project"] else ""))
    print(f"tasks: {s['tasks_done']} done / {s['tasks_total']}")
    if s["waiting_approval"]:
        print("waiting approval: " + "; ".join(s["waiting_approval"]))
    flow = root / "overlay" / ".ai" / "scripts" / "flow.py"
    if flow.is_file():
        print()
        subprocess.run([sys.executable, str(flow), "board"])


def project_main(slug: str, argv: list[str]) -> None:
    _, entry = child(slug)
    root = child_path(entry)
    cmd = argv[0] if argv else "status"
    rest = argv[1:]
    if cmd == "flow":
        flow = root / "overlay" / ".ai" / "scripts" / "flow.py"
        if not flow.is_file():
            die(f"{slug} has no flow.py — aiw {slug} sync")
        sys.exit(subprocess.run([sys.executable, str(flow), *(rest or ["board"])], cwd=root).returncode)
    if cmd == "share":
        script = root / "scripts" / "share.sh"
        if not script.is_file():
            die(f"{slug} has no scripts/share.sh")
        sys.exit(run_bash(script, rest, cwd=root))
    if cmd == "path":
        print(root)
        return
    if cmd == "remote":
        if not rest:
            print(git("remote", "get-url", "origin", cwd=root) or "(no remote)")
            return
        if not (root / ".git").exists():
            git("init", "-q", cwd=root, check=True)
        if git("remote", "get-url", "origin", cwd=root):
            git("remote", "set-url", "origin", rest[0], cwd=root, check=True)
        else:
            git("remote", "add", "origin", rest[0], cwd=root, check=True)
        print(f"{slug}: origin = {rest[0]} (push it yourself: git -C {root} push -u origin HEAD)")
        record_project(slug, root)
        return
    p = argparse.ArgumentParser(prog=f"aiw {slug}")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status").add_argument("--json", action="store_true")
    sub.add_parser("sync").add_argument("--dry-run", action="store_true")
    k = sub.add_parser("install"); k.add_argument("repo"); k.add_argument("--no-kb-pointer", action="store_true")
    k.add_argument("--dry-run", action="store_true")
    sub.add_parser("export").add_argument("--dry-run", action="store_true")
    sub.add_parser("candidates").add_argument("--since")
    k = sub.add_parser("migrate"); k.add_argument("what", choices=["knowledge"]); k.add_argument("--dry-run", action="store_true")
    a = p.parse_args([cmd, *rest])
    if a.cmd == "status":
        if a.json:
            print(json.dumps(child_status(slug, entry, template_version()), ensure_ascii=False, indent=2))
        else:
            project_status(slug, entry)
    elif a.cmd == "sync":
        cmd_sync(argparse.Namespace(slug=slug, all=False, dry_run=a.dry_run))
    elif a.cmd == "install":
        cmd_install(argparse.Namespace(slug=slug, repo=a.repo, no_kb_pointer=a.no_kb_pointer, dry_run=a.dry_run))
    elif a.cmd == "export":
        kb_export(argparse.Namespace(slug=slug, dry_run=a.dry_run))
    elif a.cmd == "candidates":
        kb_candidates(argparse.Namespace(slug=slug, since=a.since))
    elif a.cmd == "migrate":
        cmd_migrate(slug, entry, a.dry_run)


def main() -> None:
    argv = sys.argv[1:]
    if argv and argv[0] not in TOP and not argv[0].startswith("-"):
        if argv[0] in registry()["children"]:
            return project_main(argv[0], argv[1:])
        die(f"'{argv[0]}' is neither an aiw command nor a project here — aiw list · aiw add --name {argv[0]} …")
    p = argparse.ArgumentParser(prog="aiw", description="aiw — projects, feature lifecycle and knowledge for a team (aiw help)")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("help"); s.set_defaults(fn=lambda a: print(__doc__))
    s = sub.add_parser("cli"); s.add_argument("--dir"); s.set_defaults(fn=cmd_cli)
    s = sub.add_parser("init"); s.add_argument("--name", default=""); s.add_argument("--remote", default="")
    s.add_argument("--upstream", default=""); s.set_defaults(fn=cmd_init)
    s = sub.add_parser("add"); s.add_argument("--name", default=""); s.add_argument("--all", action="store_true"); s.add_argument("--remote", default="")
    s.add_argument("--path"); s.add_argument("--project", default=""); s.add_argument("--code-repo", default="")
    s.add_argument("--prefix", default="pj"); s.add_argument("--track", default="main"); s.add_argument("--base-branch", default="main")
    s.add_argument("--ws-branch", default="main"); s.add_argument("--kb-project", default=None); s.set_defaults(fn=cmd_add)
    s = sub.add_parser("list"); s.set_defaults(fn=cmd_list)
    s = sub.add_parser("status"); s.add_argument("--json", action="store_true"); s.add_argument("--save", action="store_true")
    s.set_defaults(fn=cmd_status)
    s = sub.add_parser("sync"); s.add_argument("slug", nargs="?"); s.add_argument("--all", action="store_true")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=lambda a: cmd_sync(argparse.Namespace(slug=a.slug, all=a.all or not a.slug, dry_run=a.dry_run)))
    s = sub.add_parser("share"); s.add_argument("--dry-run", action="store_true"); s.add_argument("--no-push", action="store_true")
    s.set_defaults(fn=kb_share)
    for name in ("refresh", "build", "viewer"):
        s = sub.add_parser(name); s.set_defaults(fn=lambda a, n=name: cmd_kb(argparse.Namespace(kb_cmd=n, args=a.args)), args=[])
    for name in ("test", "mcp", "leaks"):
        s = sub.add_parser(name); s.set_defaults(fn=lambda a, n=name: cmd_kb(argparse.Namespace(kb_cmd=n)))
    s = sub.add_parser("import"); s.add_argument("path"); s.set_defaults(fn=lambda a: kb_import(a.path))
    s = sub.add_parser("repath"); s.add_argument("--from", dest="old", required=True)
    s.set_defaults(fn=lambda a: cmd_kb(argparse.Namespace(kb_cmd="repath", old=a.old)))
    s = sub.add_parser("upgrade"); s.set_defaults(fn=cmd_upgrade)
    s = sub.add_parser("doctor"); s.set_defaults(fn=cmd_doctor)
    # earlier command names, kept working (not documented)
    s = sub.add_parser("new"); s.add_argument("slug"); add_vars(s); s.add_argument("--path"); s.add_argument("--git", action="store_true")
    s.set_defaults(fn=cmd_new)
    s = sub.add_parser("clone"); s.add_argument("url"); s.add_argument("--slug"); s.add_argument("--path"); s.set_defaults(fn=cmd_clone)
    s = sub.add_parser("adopt"); s.add_argument("path"); s.add_argument("--slug", required=True); add_vars(s)
    s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_adopt)
    s = sub.add_parser("install"); s.add_argument("slug"); s.add_argument("repo"); s.add_argument("--no-kb-pointer", action="store_true")
    s.add_argument("--dry-run", action="store_true"); s.set_defaults(fn=cmd_install)
    s = sub.add_parser("kb"); ks = s.add_subparsers(dest="kb_cmd", required=True)
    ks.add_parser("init"); ks.add_parser("leaks"); ks.add_parser("status"); ks.add_parser("test"); ks.add_parser("mcp")
    k = ks.add_parser("share"); k.add_argument("--dry-run", action="store_true"); k.add_argument("--no-push", action="store_true")
    k = ks.add_parser("import"); k.add_argument("path")
    k = ks.add_parser("repath"); k.add_argument("--from", dest="old", required=True)
    for name in ("refresh", "build", "viewer"):
        k = ks.add_parser(name); k.set_defaults(args=[])
    k = ks.add_parser("export"); k.add_argument("slug"); k.add_argument("--dry-run", action="store_true")
    k = ks.add_parser("candidates"); k.add_argument("slug"); k.add_argument("--since")
    s.set_defaults(fn=cmd_kb)
    s = sub.add_parser("team"); ts = s.add_subparsers(dest="team_cmd", required=True)
    t = ts.add_parser("init"); t.add_argument("--name", required=True); t.add_argument("--remote", default="")
    t.add_argument("--upstream", default=""); s.set_defaults(fn=cmd_team)
    a, extra = p.parse_known_args(argv)
    if extra:   # only the knowledge tool wrappers pass options through (aiw refresh --status …)
        if a.cmd in {"refresh", "build", "viewer"} or (a.cmd == "kb" and a.kb_cmd in {"refresh", "build", "viewer"}):
            a.args = extra
        else:
            p.error(f"unrecognized arguments: {' '.join(extra)}")
    a.fn(a)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Feature lifecycle helper for the {{PROJECT}} AI workspace (stdlib only).

Process: .ai/workflows/lifecycle.md. Features live in .ai/features/F<NNN>-<slug>/.

  flow.py new "<title>" [--owner NAME] [--req] [--size lite|full]
                                                 create a feature folder (stage requirement with --req, else define)
  flow.py board [--all] [--json]                 every feature: stage, next gate, tasks, last update
  flow.py show F012                              stage, gate log, tasks, checks for the current gate
  flow.py check F012 [--stage S]                 run the automatic gate checks (exit 1 when one fails)
  flow.py gate F012 --result R --by NAME [--note TEXT] [--back-to STAGE]
                                                 record a gate result (PASS | WAIVED | APPROVED | REJECTED)
  flow.py next F012 [--json]                     what to do now: work (skill), record PASS, or wait for an approver
  flow.py size F012 lite|full --by NAME --note TEXT
                                                 change the size before Build (lite merges gates — lifecycle.md §6)
  flow.py doc F012 PLAN                          create a missing document from the template (never overwrites)
  flow.py drop F012 --by NAME --note TEXT        stop a feature (stage dropped)
  flow.py archive [--keep-days N] [--dry-run]    move finished task rows (✅ / ⛔) out of progress.md
                                                 into progress-archive.md, and their logs into log/archive/
  flow.py counts [--json]                        task counts per group, active + archived (no need to read the archive)
  flow.py reopen A-1 --by NAME --note TEXT       finished task → 🟡 again (row and log back from the archive);
                                                 refused for tasks of a done / dropped feature

Only this script writes `stage:` and the gate log in STATE.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

if sys.platform == "win32" and not sys.flags.utf8_mode:   # Windows: UTF-8 for files and output (Vietnamese text, ✅ ❌)
    import os
    import subprocess
    os.environ["PYTHONUTF8"] = "1"
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv]).returncode)

AI = Path(__file__).resolve().parent.parent
TRACK = "{{TRACK}}"
FEATURES = AI / "features"
TEMPLATES = AI / "templates" / "feature"
PROGRESS = AI / "tasks" / TRACK / "progress.md"
ARCHIVE = AI / "tasks" / TRACK / "progress-archive.md"
LOGDIR = AI / "tasks" / TRACK / "log"
TASK_ID = r"[A-Za-z][A-Za-z0-9]*-\d+[a-z]?"
DONE = {"✅", "⛔"}
CHANGELOG = AI / "CHANGELOG.md"
TEAM = AI / "TEAM.md"

STAGES = ["requirement", "define", "plan", "build", "test", "review", "ship", "learn"]
NUM = {s: f"{i:02d}" for i, s in enumerate(STAGES)}
SKILL = {s: f"/{{PREFIX}}-{'req' if s == 'requirement' else s}" for s in STAGES}
OK_RESULTS = {"PASS", "WAIVED", "APPROVED"}
STALE_DAYS = 5
# Documents created from .ai/templates/feature/ when a feature enters the stage
STAGE_DOCS = {"plan": ["CONTRACT.md", "PLAN.md"], "test": ["TEST-REPORT.md"],
              "review": ["REVIEW-REPORT.md"], "learn": ["RETRO.md"]}
# Gate of each stage per feature size: (checks it runs, hard?, next stage). lifecycle.md §6:
# "lite" merges Define+Plan (one hard gate), Test+Review (one gate) and Ship+Learn (one hard gate).
FLOWS = {
    "full": {"requirement": (["requirement"], False, "define"), "define": (["define"], False, "plan"),
             "plan": (["plan"], True, "build"), "build": (["build"], False, "test"),
             "test": (["test"], False, "review"), "review": (["review"], True, "ship"),
             "ship": (["ship"], True, "learn"), "learn": (["learn"], False, "done")},
    "lite": {"requirement": (["requirement"], False, "define"), "define": (["define", "plan"], True, "build"),
             "build": (["build"], False, "test"), "test": (["test", "review"], False, "ship"),
             "ship": (["ship", "learn"], True, "done")},
}
DOCS = {"full": STAGE_DOCS,
        "lite": {"define": ["PLAN.md"], "test": ["TEST-REPORT.md", "REVIEW-REPORT.md"], "ship": ["RETRO.md"]}}
APPROVER = {"plan": "Tech Lead", "review": "a reviewer who did not write the code", "ship": "CTL / PM"}


# ---------- small helpers ----------

def today() -> str:
    return dt.date.today().isoformat()


def die(msg: str) -> None:
    print(f"flow: {msg}", file=sys.stderr)
    sys.exit(2)


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def slugify(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "feature"


def strip_noise(text: str) -> str:
    """Drop HTML comments, fenced code and inline code before looking for placeholders."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


PLACEHOLDER = re.compile(r"<(?!/?(?:br|details|summary|sub|sup|kbd|img|a|p|b|i)\b)[^<>\n]{1,80}>|\bTODO\b")


def placeholders(text: str) -> list[str]:
    return sorted({m.group(0) for m in PLACEHOLDER.finditer(strip_noise(text))})[:5]


def section(text: str, title: str) -> str:
    """Body of the first '## …title…' section (case-insensitive), without HTML comments."""
    m = re.search(rf"^##\s+(?:\d+\.\s*)?{re.escape(title)}.*?$(.*?)(?=^##\s|\Z)", text, flags=re.M | re.S | re.I)
    return re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S).strip() if m else ""


def table_rows(text: str, first_col: str) -> list[list[str]]:
    """Rows of markdown tables whose first cell matches the regex first_col."""
    rows = []
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and re.fullmatch(first_col, cells[0]):
            rows.append(cells)
    return rows


def team_names() -> set[str]:
    """Names in the first column of TEAM.md §2 'Members & roles' (the header row, in any language, is not a name)."""
    first = [c[0] for c in table_rows(section(read(TEAM), "Members"), r"[^|]+")]
    sep = [bool(re.fullmatch(r":?-+:?", c)) for c in first] + [False]
    return {c for i, c in enumerate(first) if not sep[i] and not sep[i + 1]}


# ---------- feature model ----------

class Feature:
    def __init__(self, path: Path):
        self.path = path
        self.state_file = path / "STATE.md"
        self.text = read(self.state_file)
        fm = re.match(r"^---\n(.*?)\n---\n", self.text, flags=re.S)
        self.meta = dict(re.findall(r"^(\w+):\s*(.*)$", fm.group(1), flags=re.M)) if fm else {}
        self.id = self.meta.get("id", path.name.split("-")[0])
        self.num = self.id[1:]

    @property
    def stage(self) -> str:
        return self.meta.get("stage", "define")

    @property
    def title(self) -> str:
        return self.meta.get("title", self.path.name)

    @property
    def size(self) -> str:
        return self.meta.get("size", "full") if self.meta.get("size") in FLOWS else "full"

    @property
    def flow(self) -> dict:
        return FLOWS[self.size]

    def is_hard(self, stage: str) -> bool:
        g = self.flow.get(stage)
        return bool(g and g[1])

    def gate_label(self, stage: str) -> str:
        g = self.flow.get(stage)
        names = g[0] if g else [stage]
        return f"{NUM.get(stage, '--')} {'+'.join(names)}"

    def doc(self, name: str) -> str:
        return read(self.path / name)

    def gate_log(self) -> list[list[str]]:
        return table_rows(section(self.text, "Gate log"), r"\d{4}-\d{2}-\d{2}")

    def passed(self, stage: str) -> bool:
        rows = [r for r in self.gate_log() if len(r) >= 3 and r[1] == stage]
        if not rows:
            return False
        last = rows[-1][2]
        return last == "APPROVED" if self.is_hard(stage) else last in OK_RESULTS

    def tasks(self) -> list[list[str]]:
        """progress.md §2 rows of this feature: ID | Task | Status | Owner · PR | Evidence."""
        pattern = rf"{re.escape(self.id)}-\d+[a-z]?"
        return table_rows(read(PROGRESS), pattern) + table_rows(read(ARCHIVE), pattern)

    def acs(self) -> list[str]:
        spec = strip_noise(self.doc("SPEC.md"))
        return list(dict.fromkeys(re.findall(r"\*\*(AC-\d+)\*\*", spec)))

    def write_state(self, stage: str, row: list[str]) -> None:
        text = self.text
        text = re.sub(r"^stage:.*$", f"stage: {stage}", text, count=1, flags=re.M)
        text = re.sub(r"^updated:.*$", f"updated: {today()}", text, count=1, flags=re.M)
        line = "| " + " | ".join(c.replace("|", "/") for c in row) + " |"
        lines = text.rstrip("\n").split("\n")
        # append after the last row of the gate log table
        idx = max((i for i, l in enumerate(lines) if re.match(r"^\| \d{4}-\d{2}-\d{2} \|", l)), default=len(lines) - 1)
        lines.insert(idx + 1, line)
        self.state_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.text = read(self.state_file)


def all_features() -> list[Feature]:
    if not FEATURES.is_dir():
        return []
    return [Feature(p) for p in sorted(FEATURES.glob("F[0-9]*-*")) if (p / "STATE.md").is_file()]


def find(fid: str) -> Feature:
    fid = fid.upper()
    if re.fullmatch(r"\d+", fid):
        fid = f"F{int(fid):03d}"
    for f in all_features():
        if f.id.upper() == fid or f.path.name.upper().startswith(fid + "-"):
            return f
    die(f"feature {fid} not found in {FEATURES}")
    raise SystemExit  # for type checkers


# ---------- gate checks ----------

NO_EVIDENCE = {"", "-", "—", "–", "n/a", "na", "tbd", "?", "ok", "pass", "passed", "met", "yes", "done", "fixed", "✅"}


def has_evidence(row: list[str], col: int) -> bool:
    """The cell says something a person can check (a file, command, commit, reason), not just "ok"."""
    return len(row) > col and row[col].strip("` .").lower() not in NO_EVIDENCE


def check(f: Feature, stage: str) -> list[tuple[bool, str]]:
    r: list[tuple[bool, str]] = []

    def need(cond: bool, msg: str) -> None:
        r.append((bool(cond), msg))

    def doc_ok(name: str) -> str:
        text = f.doc(name)
        need(text, f"{name} exists")
        if text:
            ph = placeholders(text)
            need(not ph, f"{name} has no placeholders" + (f" (found: {', '.join(ph)})" if ph else ""))
        return text

    acs = f.acs()
    if stage == "requirement":
        name = f"REQ-{f.num}.md"
        text = f.doc(name)
        need(text, f"{name} exists")
        verbatim = section(text, "Verbatim request")
        need(verbatim and not placeholders(verbatim), "verbatim request recorded")
        m = re.search(r"Client confirmed:\**\s*(\w+)", text)
        need(m and m.group(1).lower() == "yes", f"client confirmed = yes (now: {m.group(1) if m else 'missing'})")
    elif stage == "define":
        text = doc_ok("SPEC.md")
        need(acs, f"acceptance criteria defined ({len(acs)} AC)")
        need(re.search(r"Level:\s*\**\s*(low|medium|high)\b", text, flags=re.I), "risk level set (low / medium / high)")
        open_q = re.findall(r"^\s*- \[ \].*$", section(text, "Open questions"), flags=re.M)
        need(not open_q, f"no open questions ({len(open_q)} unchecked)")
        if (f.path / f"REQ-{f.num}.md").is_file():
            need(f"REQ-{f.num}" in text, f"SPEC links REQ-{f.num}")
    elif stage == "plan":
        if f.size == "full" or (f.path / "CONTRACT.md").is_file():
            doc_ok("CONTRACT.md")
        plan = doc_ok("PLAN.md")
        ids = list(dict.fromkeys(re.findall(rf"\b{re.escape(f.id)}-\d+[a-z]?\b", section(plan, "Tasks"))))
        need(ids, f"tasks listed in PLAN ({len(ids)})")
        missing_ac = [a for a in acs if not re.search(rf"\b{a}\b", plan)]
        need(acs and not missing_ac, "every AC covered by a task" + (f" (missing: {', '.join(missing_ac)})" if missing_ac else ""))
        in_progress = {t[0] for t in f.tasks()}
        missing_t = [i for i in ids if i not in in_progress]
        need(ids and not missing_t, f"every task has a row in progress.md" + (f" (missing: {', '.join(missing_t)})" if missing_t else ""))
        unticked = re.findall(r"^\s*- \[ \].*$", section(plan, "Readiness"), flags=re.M)
        need(section(plan, "Readiness") and not unticked, f"readiness confirmed ({len(unticked)} unticked)")
    elif stage == "build":
        tasks = f.tasks()
        need(tasks, f"tasks in progress.md ({len(tasks)})")
        open_t = [t[0] for t in tasks if len(t) > 2 and t[2] not in {"✅", "⛔"}]
        need(tasks and not open_t, "every task ✅ or ⛔" + (f" (open: {', '.join(open_t)})" if open_t else ""))
        need(any(len(t) > 2 and t[2] == "✅" for t in tasks), "at least one task ✅")
    elif stage == "test":
        text = doc_ok("TEST-REPORT.md")
        rows = {c[0]: c for c in table_rows(section(text, "AC coverage"), r"AC-\d+")}
        need(acs, f"SPEC has acceptance criteria ({len(acs)})")
        missing = [a for a in acs if a not in rows]
        need(not missing, "every AC has a test row" + (f" (missing: {', '.join(missing)})" if missing else ""))
        bad = [f"{a}={rows[a][2]}" for a in acs if a in rows and (len(rows[a]) < 3 or rows[a][2].upper() != "PASS")]
        need(not bad, "every AC PASS" + (f" ({', '.join(bad)})" if bad else ""))
        bare = [a for a in acs if a in rows and len(rows[a]) > 2 and rows[a][2].upper() == "PASS" and not has_evidence(rows[a], 3)]
        need(not bare, "every PASS has evidence" + (f" (empty: {', '.join(bare)})" if bare else ""))
    elif stage == "review":
        text = doc_ok("REVIEW-REPORT.md")
        comp = {c[0]: c for c in table_rows(section(text, "Spec compliance"), r"AC-\d+")}
        notmet = [a for a in acs if a not in comp or len(comp[a]) < 2 or comp[a][1].lower() != "met"]
        need(acs and not notmet, "every AC met" + (f" (not met / missing: {', '.join(notmet)})" if notmet else ""))
        nowhere = [a for a in acs if a in comp and a not in notmet and not has_evidence(comp[a], 2)]
        need(not nowhere, "every met AC says where (file:line / PR)" + (f" (empty: {', '.join(nowhere)})" if nowhere else ""))
        verdicts = {"fixed", "false positive", "accepted risk", "won't fix", "deferred"}
        findings = table_rows(section(text, "Findings"), r"R-\d+")
        no_verdict = [c[0] for c in findings if len(c) < 4 or c[3].lower() not in verdicts]
        need(not no_verdict, f"every finding has a verdict ({len(findings)} findings)" + (f" (missing: {', '.join(no_verdict)})" if no_verdict else ""))
        open_must = [c[0] for c in findings if len(c) >= 4 and c[1].lower() == "must" and c[3].lower() not in {"fixed", "false positive"}]
        need(not open_must, "no open must-fix" + (f" ({', '.join(open_must)})" if open_must else ""))
        no_note = [c[0] for c in findings if len(c) >= 4 and c[1].lower() == "must" and c[0] not in open_must and not has_evidence(c, 4)]
        need(not no_note, "every closed must-fix has a note (commit / why it is false)" + (f" (empty: {', '.join(no_note)})" if no_note else ""))
        need(len(section(text, "Security")) > 20, "security section filled")
    elif stage == "ship":
        for s in [x for x in f.flow if x not in {"requirement", "ship", "learn"}]:
            need(f.passed(s), f"gate {f.gate_label(s)} passed" + (" (APPROVED)" if f.is_hard(s) else ""))
        need(re.search(rf"\[{re.escape(f.id)}\]|\b{re.escape(f.id)}\b", strip_noise(read(CHANGELOG))), f"CHANGELOG.md has an entry for {f.id}")
    elif stage == "learn":
        text = doc_ok("RETRO.md")
        items = re.findall(r"^\s*[-*] \S.*$", section(text, "Knowledge updates"), flags=re.M)
        need(items, f"knowledge updates recorded ({len(items)})")
    else:
        need(False, f"no gate for stage '{stage}'")
    return r


def gate_checks(f: Feature, stage: str) -> list[tuple[bool, str]]:
    """Checks of the gate that closes `stage` for this feature's size (merged stages run all their checks)."""
    names = f.flow[stage][0] if stage in f.flow else [stage]
    out: list[tuple[bool, str]] = []
    for n in names:
        out += [(ok, f"[{n}] {msg}" if len(names) > 1 else msg) for ok, msg in check(f, n)]
    return out


def print_checks(f: Feature, stage: str, single: bool = False) -> bool:
    res = check(f, stage) if single else gate_checks(f, stage)
    hard = f.is_hard(stage) and not single
    kind = "HARD GATE" if hard else "gate"
    label = f"{NUM.get(stage, '--')} {stage.upper()}" if single else f.gate_label(stage).upper()
    print(f"{f.id} · {label} · {kind} · size {f.size}")
    for ok, msg in res:
        print(f"  {'✅' if ok else '❌'} {msg}")
    passed = all(ok for ok, _ in res)
    if passed:
        print("  → checks green" + (" — needs APPROVED from a named person" if hard else " — PASS can be recorded"))
    else:
        print("  → not ready" + ("" if hard else " (a named person may WAIVE with a reason)"))
    return passed


# ---------- commands ----------

def render(f: Feature, name: str, stage: str) -> bool:
    """Create <name> in the feature folder from the template (never overwrites)."""
    dest = f.path / name
    if dest.exists() or not (TEMPLATES / name).is_file():
        return False
    values = {"[[ID]]": f.id, "[[NNN]]": f.num, "[[TITLE]]": f.title, "[[DATE]]": today(),
              "[[OWNER]]": f.meta.get("owner", "<owner>"), "[[STAGE]]": stage, "[[SIZE]]": f.size}
    text = read(TEMPLATES / name)
    for k, v in values.items():
        text = text.replace(k, v)
    dest.write_text(text, encoding="utf-8")
    return True


def cmd_new(a) -> None:
    if not TEMPLATES.is_dir():
        die(f"templates missing: {TEMPLATES}")
    FEATURES.mkdir(parents=True, exist_ok=True)
    nums = [int(m.group(1)) for p in FEATURES.glob("F*") if (m := re.match(r"F(\d+)-", p.name))]
    num = f"{(max(nums) + 1) if nums else 1:03d}"
    fid = f"F{num}"
    dest = FEATURES / f"{fid}-{slugify(a.title)}"
    dest.mkdir()
    stage = "requirement" if a.req else "define"
    values = {"[[ID]]": fid, "[[NNN]]": num, "[[TITLE]]": a.title, "[[DATE]]": today(),
              "[[OWNER]]": a.owner or "<owner>", "[[STAGE]]": stage, "[[SIZE]]": a.size}
    files = ["STATE.md", "SPEC.md"] + (["REQ.md"] if a.req else [])
    for name in files:
        text = read(TEMPLATES / name)
        for k, v in values.items():
            text = text.replace(k, v)
        out = f"REQ-{num}.md" if name == "REQ.md" else name
        (dest / out).write_text(text, encoding="utf-8")
    f = Feature(dest)
    for name in DOCS[f.size].get(stage, []):
        render(f, name, stage)
    print(f"created {dest.relative_to(AI.parent) if AI.parent in dest.parents else dest} (stage {stage}, size {a.size})")
    print(f"next: {SKILL[stage]} {fid}")


def row_for(f: Feature) -> dict:
    tasks = f.tasks()
    done = sum(1 for t in tasks if len(t) > 2 and t[2] == "✅")
    try:
        age = (dt.date.today() - dt.date.fromisoformat(f.meta.get("updated", today()))).days
    except ValueError:
        age = 0
    stage = f.stage
    nxt = "" if stage in {"done", "dropped"} else f.gate_label(stage) + (" (hard)" if f.is_hard(stage) else "")
    return {"id": f.id, "title": f.title, "stage": stage, "size": f.size, "next_gate": nxt, "owner": f.meta.get("owner", ""),
            "risk": f.meta.get("risk", ""), "tasks_done": done, "tasks_total": len(tasks),
            "updated": f.meta.get("updated", ""), "days_since_update": age,
            "stale": age > STALE_DAYS and stage not in {"done", "dropped"}, "path": str(f.path)}


def cmd_board(a) -> None:
    rows = [row_for(f) for f in all_features()]
    if not a.all:
        rows = [r for r in rows if r["stage"] not in {"done", "dropped"}]
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    if not rows:
        print("No features yet. Create one: /{{PREFIX}}-req (client request) or /{{PREFIX}}-define (internal).")
        return
    order = {s: i for i, s in enumerate(STAGES + ["done", "dropped"])}
    rows.sort(key=lambda r: (order.get(r["stage"], 99), r["id"]))
    print("| ID | Feature | Size | Stage → gate | Owner | Risk | Tasks | Updated |")
    print("|---|---|---|---|---|---|---:|---|")
    for r in rows:
        flag = " ⚠ stale" if r["stale"] else ""
        tasks = f"{r['tasks_done']}/{r['tasks_total']}" if r["tasks_total"] else "—"
        print(f"| {r['id']} | {r['title']} | {r['size']} | {r['next_gate'] or r['stage']} | {r['owner']} | {r['risk']} | {tasks} | {r['updated']}{flag} |")
    counts = {}
    for r in rows:
        counts[r["stage"]] = counts.get(r["stage"], 0) + 1
    print("\nBy stage: " + " · ".join(f"{(NUM[s] + ' ') if s in NUM else ''}{s} {n}" for s, n in sorted(counts.items(), key=lambda x: order.get(x[0], 99))))


def cmd_show(a) -> None:
    f = find(a.feature)
    r = row_for(f)
    print(f"# {f.id} — {f.title}\nstage: {f.stage} · size: {f.size} · owner: {r['owner']} · risk: {r['risk']} · updated: {r['updated']} · {f.path}")
    print("\nGate log:")
    for g in f.gate_log():
        print("  " + " · ".join(g))
    tasks = f.tasks()
    if tasks:
        print("\nTasks (progress.md):")
        for t in tasks:
            print("  " + " | ".join(t[:4]))
    if f.stage in f.flow:
        print()
        print_checks(f, f.stage)
        print(f"next: {SKILL[f.stage]} {f.id}")


def cmd_check(a) -> None:
    f = find(a.feature)
    if a.stage:  # one stage's own checks, whatever the size
        sys.exit(0 if print_checks(f, a.stage, single=True) else 1)
    if f.stage not in f.flow:
        die(f"{f.id} is '{f.stage}' — nothing to check")
    sys.exit(0 if print_checks(f, f.stage) else 1)


def check_person(by: str) -> str:
    by = by.strip()
    if by.upper() == "AI":
        die("--by must be a person from TEAM.md; the AI never approves or waives (lifecycle.md §2)")
    names = team_names()
    if not names:                  # never skip the check: anybody could approve
        die("no members found in TEAM.md, so nobody can be checked — it needs a heading '## 2. Members & roles' "
            "(a translation may follow: '## 2. Members & roles (…)') and a table with the names in the first column")
    if by not in names:
        die(f"'{by}' is not in TEAM.md §2 ({', '.join(sorted(names))})")
    return by


def cmd_gate(a) -> None:
    f = find(a.feature)
    stage, res = f.stage, a.result.upper()
    if stage not in f.flow:
        die(f"{f.id} is '{stage}' — no gate to record")
    hard = f.is_hard(stage)
    order = list(f.flow)
    by = check_person(a.by)
    if res not in {"PASS", "WAIVED", "APPROVED", "REJECTED"}:
        die("--result must be PASS, WAIVED, APPROVED or REJECTED")
    if hard and res in {"PASS", "WAIVED"}:
        die(f"{f.gate_label(stage)} is a HARD gate: only APPROVED (by a named person) or REJECTED")
    if not hard and res == "APPROVED":
        res = "PASS"
    if res in {"WAIVED", "REJECTED"} and not a.note:
        die(f"{res} needs --note with the reason")
    green = all(ok for ok, _ in gate_checks(f, stage))
    if res in {"PASS", "APPROVED"} and not green:
        print_checks(f, stage)
        die(f"checks are not green — fix them first" + ("" if hard else " or record WAIVED with a reason"))
    if res == "REJECTED":
        back = a.back_to or stage
        if back not in order or order.index(back) > order.index(stage):
            die(f"--back-to must be {stage} or an earlier stage of a {f.size} feature ({', '.join(order[:order.index(stage) + 1])})")
        new_stage = back
    else:
        new_stage = f.flow[stage][2]
    note = a.note or ("checks green" if res != "REJECTED" else "")
    if res == "REJECTED" and new_stage != stage:
        note += f" → back to {new_stage}"
    f.write_state(new_stage, [today(), stage, res, by, note])
    if "define" in f.flow[stage][0] and res != "REJECTED":
        m = re.search(r"Level:\s*\**\s*(low|medium|high)\b", f.doc("SPEC.md"), flags=re.I)
        if m:  # keep STATE risk in sync with the approved spec
            f.state_file.write_text(re.sub(r"^risk:.*$", f"risk: {m.group(1).lower()}", f.text, count=1, flags=re.M), encoding="utf-8")
            f.text = read(f.state_file)
    print(f"{f.id}: {f.gate_label(stage)} {res} by {by} → stage {new_stage}")
    for name in DOCS[f.size].get(new_stage, []):
        if render(f, name, new_stage):
            print(f"created {name} from template")
    if new_stage in f.flow:
        print(f"next: {SKILL[new_stage]} {f.id}")


def cmd_next(a) -> None:
    f = find(a.feature)
    stage = f.stage
    out = {"id": f.id, "size": f.size, "stage": stage}
    if stage not in f.flow:
        out.update(action="none", message=f"{f.id} is {stage} — nothing to do")
    else:
        green = all(ok for ok, _ in gate_checks(f, stage))
        hard = f.is_hard(stage)
        names = f.flow[stage][0]
        out.update(gate=f.gate_label(stage), hard=hard, green=green, skill=f"{SKILL[stage]} {f.id}")
        if not green:
            missing = [msg for ok, msg in gate_checks(f, stage) if not ok]
            out.update(action="work", missing=missing,
                       message=f"run {SKILL[stage]} {f.id} — {len(missing)} check(s) open")
        elif hard:
            who = next((APPROVER[n] for n in ("ship", "review", "plan") if n in names), "a named person")
            out.update(action="await_approval", approver=who,
                       message=f"checks green — HARD gate {f.gate_label(stage)} waits for APPROVED by {who}")
        else:
            nxt = f.flow[stage][2]
            out.update(action="record_pass", then=(f"{SKILL[nxt]} {f.id}" if nxt in f.flow else "done"),
                       message=f"checks green — record PASS (flow.py gate {f.id} --result PASS --by <you>), then {SKILL.get(nxt, 'done')}")
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"{f.id} · size {f.size} · stage {stage}: {out['message']}")
        for m in out.get("missing", []):
            print(f"  ❌ {m}")


def cmd_size(a) -> None:
    f = find(a.feature)
    by = check_person(a.by)
    if a.size == f.size:
        die(f"{f.id} is already {a.size}")
    if f.stage not in {"requirement", "define", "plan"}:
        die(f"{f.id} is at {f.stage}: size can change only before Build — use "
            f"'gate {f.id} --result REJECTED --back-to define' first (change control, lifecycle.md §5)")
    stage = "define" if f.stage == "plan" and a.size == "lite" else f.stage  # lite has no separate plan stage
    f.text = re.sub(r"^size:.*$", f"size: {a.size}", f.text, count=1, flags=re.M) if re.search(r"^size:", f.text, flags=re.M) \
        else re.sub(r"^(stage:.*)$", rf"\1\nsize: {a.size}", f.text, count=1, flags=re.M)
    f.write_state(stage, [today(), "size", f"{f.size} → {a.size}", by, a.note])
    f = Feature(f.path)
    for name in DOCS[f.size].get(stage, []) + (["CONTRACT.md", "PLAN.md"] if stage == "plan" else []):
        if render(f, name, stage):
            print(f"created {name} from template")
    print(f"{f.id}: size {a.size}, stage {stage}. next: {SKILL[stage]} {f.id}")


def cmd_doc(a) -> None:
    f = find(a.feature)
    name = a.name if a.name.endswith(".md") else f"{a.name.upper()}.md"
    if name == "REQ.md":
        dest = f.path / f"REQ-{f.num}.md"
        if dest.exists():
            die(f"{dest.name} already exists")
        render(f, "REQ.md", f.stage) and (f.path / "REQ.md").rename(dest)
        print(f"created {dest.name}")
        return
    if not (TEMPLATES / name).is_file():
        die(f"no template {name} (have: {', '.join(p.name for p in TEMPLATES.glob('*.md'))})")
    print(f"created {name}" if render(f, name, f.stage) else f"{name} already exists — left unchanged")


# ---------- task archive ----------

ARCHIVE_HEAD = """# Progress archive: {track}

> Finished task rows (✅ / ⛔) moved out of `progress.md` by `python3 .ai/scripts/flow.py archive`, so sessions that read
> `progress.md` stay small. **Do not read this file to answer status questions** — counts: `flow.py counts`; one old task:
> `grep "^| <ID> |" progress-archive.md` and `log/archive/<ID>.md`. Same columns as `progress.md` §2. Never edit by hand.

## Archived tasks
"""
TABLE_HEAD = "| ID  | Task | Status | Owner · PR | Evidence / remaining |\n| --- | ---- | :----: | ---------- | -------------------- |"


def task_rows(text: str, only_section2: bool = True):
    """Yield (group heading, line index, cells) for task rows; in progress.md only inside §2."""
    lines = text.split("\n")
    in2, group = not only_section2, ""
    for i, line in enumerate(lines):
        if only_section2 and re.match(r"^## 2\.", line):
            in2 = True
            continue
        if only_section2 and in2 and re.match(r"^## \d", line):
            break
        if line.startswith("### "):
            group = line[4:].strip()
        if in2 and line.lstrip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and re.fullmatch(TASK_ID, cells[0]):
                yield group, i, cells


def last_activity(task: str) -> dt.date | None:
    """Newest date in log/<task>.md (commit rows and notes)."""
    dates = re.findall(r"\b(\d{4}-\d{2}-\d{2})\b", read(LOGDIR / f"{task}.md"))
    try:
        return max(dt.date.fromisoformat(d) for d in dates) if dates else None
    except ValueError:
        return None


def feature_closed(task: str) -> bool:
    m = re.match(r"^(F\d+)-\d+", task)
    if not m:
        return True
    for f in all_features():
        if f.id == m.group(1):
            return f.stage in {"done", "dropped"}
    return True  # feature folder gone: nothing depends on the row any more


def cmd_archive(a) -> None:
    text = read(PROGRESS)
    if not text:
        die(f"{PROGRESS} not found")
    cutoff = dt.date.today() - dt.timedelta(days=a.keep_days)
    moving, kept_recent, kept_feature = [], 0, 0
    for group, i, cells in task_rows(text):
        if len(cells) < 3 or cells[2] not in DONE:
            continue
        if not feature_closed(cells[0]):
            kept_feature += 1
            continue
        last = last_activity(cells[0])
        if last and last > cutoff:
            kept_recent += 1
            continue
        moving.append((group, i, cells[0]))
    print(f"archive: {len(moving)} row(s) to move · kept {kept_recent} finished in the last {a.keep_days} days"
          f" · kept {kept_feature} of features not done yet")
    for group, _, tid in moving:
        print(f"  {tid}  ({group or 'no group'})")
    if a.dry_run or not moving:
        return
    lines = text.split("\n")
    by_group: dict[str, list[str]] = {}
    for group, i, _ in moving:
        by_group.setdefault(group, []).append(lines[i])
    drop = {i for _, i, _ in moving}
    PROGRESS.write_text("\n".join(l for k, l in enumerate(lines) if k not in drop), encoding="utf-8")

    arch = read(ARCHIVE) or ARCHIVE_HEAD.format(track=TRACK)
    for group, rows in by_group.items():
        heading = f"### {group}" if group else "### (no group)"
        if heading in arch:
            # append after the last row of that group's table
            start = arch.index(heading)
            nxt = arch.find("\n### ", start + 1)
            end = len(arch.rstrip("\n")) if nxt == -1 else nxt
            block = arch[start:end].rstrip("\n") + "\n" + "\n".join(rows) + "\n"
            arch = arch[:start] + block + ("\n" if nxt != -1 else "") + arch[end:].lstrip("\n")
        else:
            arch = arch.rstrip("\n") + f"\n\n{heading}\n\n{TABLE_HEAD}\n" + "\n".join(rows) + "\n"
    ARCHIVE.write_text(arch.rstrip("\n") + "\n", encoding="utf-8")

    moved_logs = 0
    (LOGDIR / "archive").mkdir(parents=True, exist_ok=True)
    for _, _, tid in moving:
        src, dst = LOGDIR / f"{tid}.md", LOGDIR / "archive" / f"{tid}.md"
        if src.is_file():
            if dst.is_file():  # archived before, reopened, finished again: keep one timeline
                dst.write_text(read(dst).rstrip("\n") + "\n\n" + read(src), encoding="utf-8")
                src.unlink()
            else:
                shutil.move(str(src), str(dst))
            moved_logs += 1
    print(f"moved {len(moving)} row(s) → {ARCHIVE.name}, {moved_logs} log(s) → log/archive/. Share with scripts/share.sh.")


def row_line(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def insert_row(text: str, group: str, line: str) -> str:
    """Put a task row back into progress.md §2 under its group (created when missing)."""
    lines = text.split("\n")
    start = next((i for i, l in enumerate(lines) if re.match(r"^## 2\.", l)), None)
    if start is None:
        die("progress.md has no '## 2.' section")
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^## \d", lines[i])), len(lines))
    head = next((i for i in range(start, end) if lines[i].strip() == f"### {group}"), None)
    if head is not None:
        i = head + 1
        while i < end and not lines[i].lstrip().startswith("|"):
            i += 1
        while i < end and lines[i].lstrip().startswith("|"):
            i += 1
        lines.insert(i, line)
    else:
        sep = end
        while sep - 1 > start and lines[sep - 1].strip() in {"", "---"}:
            sep -= 1
        lines[sep:sep] = ["", f"### {group}", "", *TABLE_HEAD.split("\n"), line]
    return "\n".join(lines)


def add_note(log: Path, task: str, title: str, note_line: str) -> None:
    text = read(log)
    if not text:
        text = (f"# {task} — {title or '…'}\n\n> Commits are logged by the hook. Notes: newest first.\n\n"
                "## Notes\n\n## Commits\n\n| Time | Who | Commit | Subject | Files | Branch |\n|---|---|---|---|---:|---|\n")
    if "## Notes\n" in text:
        text = text.replace("## Notes\n\n", f"## Notes\n\n{note_line}\n", 1) if "## Notes\n\n" in text \
            else text.replace("## Notes\n", f"## Notes\n{note_line}\n", 1)
    else:
        text = text.rstrip("\n") + f"\n\n## Notes\n\n{note_line}\n"
    log.write_text(text, encoding="utf-8")


def cmd_reopen(a) -> None:
    by = check_person(a.by)
    task = a.task.strip()
    m = re.match(r"^(F\d+)-\d+", task, flags=re.I)
    if m:
        f = next((x for x in all_features() if x.id.upper() == m.group(1).upper()), None)
        if f and f.stage in {"done", "dropped"}:
            die(f"{task} belongs to {f.id}, which is {f.stage}: never reopen it — create a new task "
                f"(commit trailer 'Refs: {task}') or a new feature with 'related: {f.id}' (lifecycle.md §5)")
    prog, arch = read(PROGRESS), read(ARCHIVE)
    active = {c[0]: (g, i, c) for g, i, c in task_rows(prog)}
    archived = {c[0]: (g, i, c) for g, i, c in task_rows(arch, False)}
    if task in active:
        g, i, cells = active[task]
        if len(cells) < 3 or cells[2] not in DONE:
            die(f"{task} is already open ({cells[2] if len(cells) > 2 else '?'}) — nothing to reopen")
        lines = prog.split("\n")
        was = cells[2]
        cells[2] = "🟡"
        lines[i] = row_line(cells)
        PROGRESS.write_text("\n".join(lines), encoding="utf-8")
        where = "progress.md"
    elif task in archived:
        g, i, cells = archived[task]
        alines = arch.split("\n")
        del alines[i]
        ARCHIVE.write_text("\n".join(alines), encoding="utf-8")
        was = cells[2] if len(cells) > 2 else "✅"
        cells[2] = "🟡"
        PROGRESS.write_text(insert_row(prog, g or "(no group)", row_line(cells)), encoding="utf-8")
        where = "progress-archive.md → progress.md"
    else:
        die(f"{task} not found in progress.md or progress-archive.md")
    # one timeline: archived log (older) + active log (newer, e.g. restored commits)
    log, old = LOGDIR / f"{task}.md", LOGDIR / "archive" / f"{task}.md"
    if old.is_file():
        merged = read(old).rstrip("\n") + ("\n\n" + read(log) if log.is_file() else "\n")
        LOGDIR.mkdir(parents=True, exist_ok=True)
        log.write_text(merged, encoding="utf-8")
        old.unlink()
    add_note(log, task, cells[1] if len(cells) > 1 else "", f"- [{today()}] {by}: {was} → 🟡 reopened — {a.note}")
    print(f"{task}: reopened → 🟡 ({where}); note added to log/{task}.md. Share with scripts/share.sh.")


def cmd_counts(a) -> None:
    groups: dict[str, dict] = {}
    done_ids: list[str] = []

    def new_group(title: str) -> dict:
        return {"title": title, "active": 0, "archived": 0, "by_status": {}}

    # Keep the order of progress.md §2 (also groups whose rows are all archived);
    # the key is the full heading: "Wave 1 — Branch A" and "Wave 1 — Branch B" are different groups.
    prog = read(PROGRESS)
    m = re.search(r"^## 2\..*?(?=^## \d|\Z)", prog, flags=re.M | re.S)
    for h in re.findall(r"^### (.+)$", m.group(0) if m else "", flags=re.M):
        groups.setdefault(h.strip(), new_group(h.strip()))

    def add(text: str, archived: bool, section2: bool) -> None:
        for group, _, cells in task_rows(text, section2):
            key = group.strip() or "(no group)"
            g = groups.setdefault(key, new_group(key))
            status = cells[2] if len(cells) > 2 else "?"
            g["by_status"][status] = g["by_status"].get(status, 0) + 1
            g["archived" if archived else "active"] += 1
            if status == "✅":
                done_ids.append(cells[0])

    add(prog, False, True)
    add(read(ARCHIVE), True, False)  # groups only in the archive come last
    total: dict[str, int] = {}
    for g in groups.values():
        for k, v in g["by_status"].items():
            total[k] = total.get(k, 0) + v
    out = {"groups": groups, "total": total, "done_ids": done_ids,
           "archived_rows": sum(g["archived"] for g in groups.values())}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return
    print("| Group | ✅ | 🟡 | ⬜ | ❓ | ⛔ | Archived |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for key, g in groups.items():
        b = g["by_status"]
        print(f"| {g['title'] or key} | " + " | ".join(str(b.get(s, 0)) for s in ["✅", "🟡", "⬜", "❓", "⛔"]) + f" | {g['archived']} |")
    print("Total: " + " · ".join(f"{k} {v}" for k, v in total.items()))


def cmd_drop(a) -> None:
    f = find(a.feature)
    f.write_state("dropped", [today(), f.stage, "DROPPED", a.by, a.note])
    print(f"{f.id}: dropped")


def main() -> None:
    p = argparse.ArgumentParser(description="Feature lifecycle helper — see .ai/workflows/lifecycle.md")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("new"); s.add_argument("title"); s.add_argument("--owner"); s.add_argument("--req", action="store_true")
    s.add_argument("--size", choices=list(FLOWS), default="full")
    s.set_defaults(fn=cmd_new)
    s = sub.add_parser("board"); s.add_argument("--all", action="store_true"); s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_board)
    s = sub.add_parser("show"); s.add_argument("feature"); s.set_defaults(fn=cmd_show)
    s = sub.add_parser("check"); s.add_argument("feature"); s.add_argument("--stage", choices=STAGES); s.set_defaults(fn=cmd_check)
    s = sub.add_parser("gate"); s.add_argument("feature"); s.add_argument("--result", required=True)
    s.add_argument("--by", required=True); s.add_argument("--note", default=""); s.add_argument("--back-to", choices=STAGES)
    s.set_defaults(fn=cmd_gate)
    s = sub.add_parser("next"); s.add_argument("feature"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_next)
    s = sub.add_parser("size"); s.add_argument("feature"); s.add_argument("size", choices=list(FLOWS))
    s.add_argument("--by", required=True); s.add_argument("--note", required=True); s.set_defaults(fn=cmd_size)
    s = sub.add_parser("doc"); s.add_argument("feature"); s.add_argument("name", help="PLAN, CONTRACT, TEST-REPORT, REVIEW-REPORT, RETRO, REQ")
    s.set_defaults(fn=cmd_doc)
    s = sub.add_parser("drop"); s.add_argument("feature"); s.add_argument("--by", required=True); s.add_argument("--note", required=True)
    s.set_defaults(fn=cmd_drop)
    s = sub.add_parser("archive"); s.add_argument("--keep-days", type=int, default=14); s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_archive)
    s = sub.add_parser("reopen"); s.add_argument("task"); s.add_argument("--by", required=True); s.add_argument("--note", required=True)
    s.set_defaults(fn=cmd_reopen)
    s = sub.add_parser("counts"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_counts)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()

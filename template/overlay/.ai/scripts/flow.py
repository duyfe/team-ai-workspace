#!/usr/bin/env python3
"""Feature lifecycle helper for the {{PROJECT}} AI workspace (stdlib only).

Process: .ai/workflows/lifecycle.md. Features live in .ai/features/F<NNN>-<slug>/.

  flow.py new "<title>" [--owner NAME] [--req]   create a feature folder (stage requirement with --req, else define)
  flow.py board [--all] [--json]                 every feature: stage, next gate, tasks, last update
  flow.py show F012                              stage, gate log, tasks, checks for the current gate
  flow.py check F012 [--stage S]                 run the automatic gate checks (exit 1 when one fails)
  flow.py gate F012 --result R --by NAME [--note TEXT] [--back-to STAGE]
                                                 record a gate result (PASS | WAIVED | APPROVED | REJECTED)
  flow.py doc F012 PLAN                          create a missing document from the template (never overwrites)
  flow.py drop F012 --by NAME --note TEXT        stop a feature (stage dropped)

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

AI = Path(__file__).resolve().parent.parent
TRACK = "{{TRACK}}"
FEATURES = AI / "features"
TEMPLATES = AI / "templates" / "feature"
PROGRESS = AI / "tasks" / TRACK / "progress.md"
CHANGELOG = AI / "CHANGELOG.md"
TEAM = AI / "TEAM.md"

STAGES = ["requirement", "define", "plan", "build", "test", "review", "ship", "learn"]
NUM = {s: f"{i:02d}" for i, s in enumerate(STAGES)}
HARD = {"plan", "review", "ship"}
SKILL = {s: f"/{{PREFIX}}-{'req' if s == 'requirement' else s}" for s in STAGES}
OK_RESULTS = {"PASS", "WAIVED", "APPROVED"}
STALE_DAYS = 5
# Documents created from .ai/templates/feature/ when a feature enters the stage
STAGE_DOCS = {"plan": ["CONTRACT.md", "PLAN.md"], "test": ["TEST-REPORT.md"],
              "review": ["REVIEW-REPORT.md"], "learn": ["RETRO.md"]}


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
    """Names in the first column of TEAM.md §2 'Members & roles'."""
    rows = table_rows(section(read(TEAM), "Members"), r"[^|]+")
    return {c[0] for c in rows if c[0] != "Name" and not re.fullmatch(r":?-+:?", c[0])}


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

    def doc(self, name: str) -> str:
        return read(self.path / name)

    def gate_log(self) -> list[list[str]]:
        return table_rows(section(self.text, "Gate log"), r"\d{4}-\d{2}-\d{2}")

    def passed(self, stage: str) -> bool:
        rows = [r for r in self.gate_log() if len(r) >= 3 and r[1] == stage]
        if not rows:
            return False
        last = rows[-1][2]
        return last == "APPROVED" if stage in HARD else last in OK_RESULTS

    def tasks(self) -> list[list[str]]:
        """progress.md §2 rows of this feature: ID | Task | Status | Owner · PR | Evidence."""
        return table_rows(read(PROGRESS), rf"{re.escape(self.id)}-\d+[a-z]?")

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
    elif stage == "review":
        text = doc_ok("REVIEW-REPORT.md")
        comp = {c[0]: c for c in table_rows(section(text, "Spec compliance"), r"AC-\d+")}
        notmet = [a for a in acs if a not in comp or len(comp[a]) < 2 or comp[a][1].lower() != "met"]
        need(acs and not notmet, "every AC met" + (f" (not met / missing: {', '.join(notmet)})" if notmet else ""))
        verdicts = {"fixed", "false positive", "accepted risk", "won't fix", "deferred"}
        findings = table_rows(section(text, "Findings"), r"R-\d+")
        no_verdict = [c[0] for c in findings if len(c) < 4 or c[3].lower() not in verdicts]
        need(not no_verdict, f"every finding has a verdict ({len(findings)} findings)" + (f" (missing: {', '.join(no_verdict)})" if no_verdict else ""))
        open_must = [c[0] for c in findings if len(c) >= 4 and c[1].lower() == "must" and c[3].lower() not in {"fixed", "false positive"}]
        need(not open_must, "no open must-fix" + (f" ({', '.join(open_must)})" if open_must else ""))
        need(len(section(text, "Security")) > 20, "security section filled")
    elif stage == "ship":
        for s in ["define", "plan", "build", "test", "review"]:
            need(f.passed(s), f"gate {NUM[s]} {s} passed" + (" (APPROVED)" if s in HARD else ""))
        need(re.search(rf"\[{re.escape(f.id)}\]|\b{re.escape(f.id)}\b", strip_noise(read(CHANGELOG))), f"CHANGELOG.md has an entry for {f.id}")
    elif stage == "learn":
        text = doc_ok("RETRO.md")
        items = re.findall(r"^\s*[-*] \S.*$", section(text, "Knowledge updates"), flags=re.M)
        need(items, f"knowledge updates recorded ({len(items)})")
    else:
        need(False, f"no gate for stage '{stage}'")
    return r


def print_checks(f: Feature, stage: str) -> bool:
    res = check(f, stage)
    kind = "HARD GATE" if stage in HARD else "gate"
    print(f"{f.id} · {NUM.get(stage, '--')} {stage.upper()} · {kind}")
    for ok, msg in res:
        print(f"  {'✅' if ok else '❌'} {msg}")
    passed = all(ok for ok, _ in res)
    if passed:
        print("  → checks green" + (" — needs APPROVED from a named person" if stage in HARD else " — PASS can be recorded"))
    else:
        print("  → not ready" + ("" if stage in HARD else " (a named person may WAIVE with a reason)"))
    return passed


# ---------- commands ----------

def render(f: Feature, name: str, stage: str) -> bool:
    """Create <name> in the feature folder from the template (never overwrites)."""
    dest = f.path / name
    if dest.exists() or not (TEMPLATES / name).is_file():
        return False
    values = {"[[ID]]": f.id, "[[NNN]]": f.num, "[[TITLE]]": f.title, "[[DATE]]": today(),
              "[[OWNER]]": f.meta.get("owner", "<owner>"), "[[STAGE]]": stage}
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
              "[[OWNER]]": a.owner or "<owner>", "[[STAGE]]": stage}
    files = ["STATE.md", "SPEC.md"] + (["REQ.md"] if a.req else [])
    for name in files:
        text = read(TEMPLATES / name)
        for k, v in values.items():
            text = text.replace(k, v)
        out = f"REQ-{num}.md" if name == "REQ.md" else name
        (dest / out).write_text(text, encoding="utf-8")
    print(f"created {dest.relative_to(AI.parent) if AI.parent in dest.parents else dest} (stage {stage})")
    print(f"next: {SKILL[stage]} {fid}")


def row_for(f: Feature) -> dict:
    tasks = f.tasks()
    done = sum(1 for t in tasks if len(t) > 2 and t[2] == "✅")
    try:
        age = (dt.date.today() - dt.date.fromisoformat(f.meta.get("updated", today()))).days
    except ValueError:
        age = 0
    stage = f.stage
    nxt = "" if stage in {"done", "dropped"} else f"{NUM.get(stage, '--')} {stage}" + (" (hard)" if stage in HARD else "")
    return {"id": f.id, "title": f.title, "stage": stage, "next_gate": nxt, "owner": f.meta.get("owner", ""),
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
    print("| ID | Feature | Stage → gate | Owner | Risk | Tasks | Updated |")
    print("|---|---|---|---|---|---:|---|")
    for r in rows:
        flag = " ⚠ stale" if r["stale"] else ""
        tasks = f"{r['tasks_done']}/{r['tasks_total']}" if r["tasks_total"] else "—"
        print(f"| {r['id']} | {r['title']} | {r['next_gate'] or r['stage']} | {r['owner']} | {r['risk']} | {tasks} | {r['updated']}{flag} |")
    counts = {}
    for r in rows:
        counts[r["stage"]] = counts.get(r["stage"], 0) + 1
    print("\nBy stage: " + " · ".join(f"{(NUM[s] + ' ') if s in NUM else ''}{s} {n}" for s, n in sorted(counts.items(), key=lambda x: order.get(x[0], 99))))


def cmd_show(a) -> None:
    f = find(a.feature)
    r = row_for(f)
    print(f"# {f.id} — {f.title}\nstage: {f.stage} · owner: {r['owner']} · risk: {r['risk']} · updated: {r['updated']} · {f.path}")
    print("\nGate log:")
    for g in f.gate_log():
        print("  " + " · ".join(g))
    tasks = f.tasks()
    if tasks:
        print("\nTasks (progress.md):")
        for t in tasks:
            print("  " + " | ".join(t[:4]))
    if f.stage in STAGES:
        print()
        print_checks(f, f.stage)
        print(f"next: {SKILL[f.stage]} {f.id}")


def cmd_check(a) -> None:
    f = find(a.feature)
    stage = a.stage or f.stage
    if stage not in STAGES:
        die(f"{f.id} is '{stage}' — nothing to check")
    sys.exit(0 if print_checks(f, stage) else 1)


def cmd_gate(a) -> None:
    f = find(a.feature)
    stage, res = f.stage, a.result.upper()
    if stage not in STAGES:
        die(f"{f.id} is '{stage}' — no gate to record")
    by = a.by.strip()
    if by.upper() == "AI":
        die("--by must be a person from TEAM.md; the AI never approves or waives (lifecycle.md §2)")
    names = team_names()
    if names and by not in names:
        die(f"'{by}' is not in TEAM.md §2 ({', '.join(sorted(names))})")
    if res not in {"PASS", "WAIVED", "APPROVED", "REJECTED"}:
        die("--result must be PASS, WAIVED, APPROVED or REJECTED")
    if stage in HARD and res in {"PASS", "WAIVED"}:
        die(f"{stage} is a HARD gate: only APPROVED (by a named person) or REJECTED")
    if stage not in HARD and res == "APPROVED":
        res = "PASS"
    if res in {"WAIVED", "REJECTED"} and not a.note:
        die(f"{res} needs --note with the reason")
    green = all(ok for ok, _ in check(f, stage))
    if res in {"PASS", "APPROVED"} and not green:
        print_checks(f, stage)
        die(f"checks are not green — fix them first" + ("" if stage in HARD else " or record WAIVED with a reason"))
    if res == "REJECTED":
        back = a.back_to or stage
        if back not in STAGES or STAGES.index(back) > STAGES.index(stage):
            die(f"--back-to must be {stage} or an earlier stage")
        new_stage = back
    else:
        i = STAGES.index(stage)
        new_stage = STAGES[i + 1] if i + 1 < len(STAGES) else "done"
    note = a.note or ("checks green" if res != "REJECTED" else "")
    if res == "REJECTED" and new_stage != stage:
        note += f" → back to {new_stage}"
    f.write_state(new_stage, [today(), stage, res, by, note])
    if stage == "define" and res != "REJECTED":
        m = re.search(r"Level:\s*\**\s*(low|medium|high)\b", f.doc("SPEC.md"), flags=re.I)
        if m:  # keep STATE risk in sync with the approved spec
            f.state_file.write_text(re.sub(r"^risk:.*$", f"risk: {m.group(1).lower()}", f.text, count=1, flags=re.M), encoding="utf-8")
            f.text = read(f.state_file)
    print(f"{f.id}: {NUM[stage]} {stage} {res} by {by} → stage {new_stage}")
    for name in STAGE_DOCS.get(new_stage, []):
        if render(f, name, new_stage):
            print(f"created {name} from template")
    if new_stage in STAGES:
        print(f"next: {SKILL[new_stage]} {f.id}")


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


def cmd_drop(a) -> None:
    f = find(a.feature)
    f.write_state("dropped", [today(), f.stage, "DROPPED", a.by, a.note])
    print(f"{f.id}: dropped")


def main() -> None:
    p = argparse.ArgumentParser(description="Feature lifecycle helper — see .ai/workflows/lifecycle.md")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("new"); s.add_argument("title"); s.add_argument("--owner"); s.add_argument("--req", action="store_true")
    s.set_defaults(fn=cmd_new)
    s = sub.add_parser("board"); s.add_argument("--all", action="store_true"); s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_board)
    s = sub.add_parser("show"); s.add_argument("feature"); s.set_defaults(fn=cmd_show)
    s = sub.add_parser("check"); s.add_argument("feature"); s.add_argument("--stage", choices=STAGES); s.set_defaults(fn=cmd_check)
    s = sub.add_parser("gate"); s.add_argument("feature"); s.add_argument("--result", required=True)
    s.add_argument("--by", required=True); s.add_argument("--note", default=""); s.add_argument("--back-to", choices=STAGES)
    s.set_defaults(fn=cmd_gate)
    s = sub.add_parser("doc"); s.add_argument("feature"); s.add_argument("name", help="PLAN, CONTRACT, TEST-REPORT, REVIEW-REPORT, RETRO, REQ")
    s.set_defaults(fn=cmd_doc)
    s = sub.add_parser("drop"); s.add_argument("feature"); s.add_argument("--by", required=True); s.add_argument("--note", required=True)
    s.set_defaults(fn=cmd_drop)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()

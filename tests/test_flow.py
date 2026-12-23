"""Tests for template/overlay/.ai/scripts/flow.py (feature lifecycle gates).

Builds a real workspace with init.sh once, copies it for every test, and drives
flow.py through its CLI the way skills do. Stdlib only:

    python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TODAY = dt.date.today().isoformat()

SPEC_OK = """---
title: SPEC — F001
requirement: REQ-001
---
# SPEC
## 4. Acceptance criteria
- **AC-1** Given a company user When they click "Sign in with Google" Then the dashboard opens
- **AC-2** Given a non-company account When it signs in Then "Account not allowed" is shown
## 6. Risk
Level: medium
## 7. Open questions
- [x] Which domains are allowed? → example.com only
"""

PLAN_OK = """# PLAN
## 2. Tasks
| ID | Task | Role | MD | ACs | Depends on | Files |
|---|---|---|---:|---|---|---|
| F001-1 | Add sign-in button | FE | 0.5 | AC-1 | — | src/login |
| F001-2 | Restrict domains | BE | 0.5 | AC-2 | F001-1 | api/auth |
## 5. Readiness
- [x] FE ok
- [x] BE ok
- [x] QA ok
"""

TEST_OK = """# TEST
## 1. AC coverage
| AC | Test | Result | Evidence |
|---|---|---|---|
| AC-1 | e2e login.spec "AC-1" | PASS | run 1 |
| AC-2 | unit auth.test "AC-2" | PASS | run 1 |
"""

REVIEW_OK = """# REVIEW
## 1. Spec compliance
| AC | Status | Where |
|---|---|---|
| AC-1 | met | src/login.tsx:10 |
| AC-2 | met | api/auth.ts:22 |
## 2. Findings
| ID | Severity | Finding | Verdict | Note |
|---|---|---|---|---|
| R-1 | must | api/auth.ts:30 token logged | Fixed | abc123 |
| R-2 | nit | naming | Won't fix | style only |
## 4. Security
Checked secrets, token handling, domain allow list, open redirects.
"""

RETRO_OK = """# RETRO
## 4. Knowledge updates
- [business] Only company domains may sign in → domain.md
"""

TASK_ROWS = """### F001 — Sign in with Google

| ID  | Task | Status | Owner · PR | Evidence / remaining |
| --- | ---- | :----: | ---------- | -------------------- |
| F001-1 | Add sign-in button | {s1} | An | |
| F001-2 | Restrict domains | {s2} | Binh | |

"""


class FlowTest(unittest.TestCase):
    base: Path
    _tmp: tempfile.TemporaryDirectory

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls._tmp.name) / "base-ws"
        r = subprocess.run(["bash", str(ROOT / "init.sh"), str(cls.base), "--yes", "--project", "Demo",
                            "--code-repo", "demo-app"], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"init.sh failed:\n{r.stdout}\n{r.stderr}")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.ws = Path(self.dir.name) / "ws"
        shutil.copytree(self.base, self.ws, symlinks=True)
        self.ai = self.ws / "overlay" / ".ai"

    def tearDown(self) -> None:
        self.dir.cleanup()

    # ---------- helpers ----------

    def flow(self, *args: str, ok: bool | None = None) -> subprocess.CompletedProcess:
        r = subprocess.run([sys.executable, str(self.ai / "scripts" / "flow.py"), *args], capture_output=True, text=True)
        if ok is True:
            self.assertEqual(r.returncode, 0, f"flow {' '.join(args)} failed:\n{r.stdout}{r.stderr}")
        elif ok is False:
            self.assertNotEqual(r.returncode, 0, f"flow {' '.join(args)} should fail:\n{r.stdout}{r.stderr}")
        return r

    def feature_dir(self, fid: str = "F001") -> Path:
        dirs = list((self.ai / "features").glob(f"{fid}-*"))
        self.assertEqual(len(dirs), 1, dirs)
        return dirs[0]

    def state(self, fid: str = "F001") -> dict:
        text = (self.feature_dir(fid) / "STATE.md").read_text(encoding="utf-8")
        return dict(re.findall(r"^(\w+):\s*(.*)$", text.split("---")[1], flags=re.M))

    def write(self, name: str, text: str, fid: str = "F001") -> None:
        (self.feature_dir(fid) / name).write_text(text, encoding="utf-8")

    def replace(self, path: Path, old: str, new: str) -> None:
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def add_tasks(self, s1: str = "⬜", s2: str = "⬜") -> None:
        p = self.ai / "tasks" / "main" / "progress.md"
        text = p.read_text(encoding="utf-8")
        text = re.sub(r"### F001 — .*?(?=\n---\n)", "", text, flags=re.S)  # drop an earlier copy
        text = text.replace("\n---\n\n## 3. Work outside", "\n" + TASK_ROWS.format(s1=s1, s2=s2) + "---\n\n## 3. Work outside", 1)
        p.write_text(text, encoding="utf-8")

    def confirm_req(self) -> None:
        req = self.feature_dir() / "REQ-001.md"
        self.replace(req, "<paste the request here>", "Chúng tôi muốn đăng nhập bằng Google Workspace.")
        self.replace(req, "Client confirmed:** pending", "Client confirmed:** yes — 2026-12-03 email")

    def to_stage(self, stage: str) -> None:
        """Drive F001 (created with --req) through the happy path up to `stage`."""
        steps = [
            ("requirement", lambda: self.confirm_req(), ["--result", "PASS", "--by", "Chi"]),
            ("define", lambda: self.write("SPEC.md", SPEC_OK), ["--result", "PASS", "--by", "Chi"]),
            ("plan", lambda: (self.write("CONTRACT.md", "# CONTRACT\nN/A — provider SDK only\n"),
                              self.write("PLAN.md", PLAN_OK), self.add_tasks()), ["--result", "APPROVED", "--by", "An"]),
            ("build", lambda: self.add_tasks("✅", "✅"), ["--result", "PASS", "--by", "An"]),
            ("test", lambda: self.write("TEST-REPORT.md", TEST_OK), ["--result", "PASS", "--by", "Chi"]),
            ("review", lambda: self.write("REVIEW-REPORT.md", REVIEW_OK), ["--result", "APPROVED", "--by", "Binh"]),
            ("ship", lambda: self.replace(self.ai / "CHANGELOG.md", "## [Unreleased]",
                                          "## [Unreleased]\n### Added\n- [F001] Sign in with Google"),
             ["--result", "APPROVED", "--by", "Chi"]),
            ("learn", lambda: self.write("RETRO.md", RETRO_OK), ["--result", "PASS", "--by", "Chi"]),
        ]
        self.flow("new", "Sign in with Google", "--owner", "Chi", "--req", ok=True)
        for name, prepare, gate in steps:
            if name == stage:
                return
            prepare()
            self.flow("gate", "F001", *gate, ok=True)
        self.assertEqual(stage, "done")

    # ---------- new / numbering / docs ----------

    def test_new_numbers_slugs_and_start_stage(self):
        r = self.flow("new", "Đăng nhập SSO", "--owner", "Chi", "--req", ok=True)
        self.assertIn("next: /pj-req F001", r.stdout)
        self.assertEqual(self.feature_dir().name, "F001-dang-nhap-sso")
        self.assertEqual(sorted(p.name for p in self.feature_dir().iterdir()), ["REQ-001.md", "SPEC.md", "STATE.md"])
        self.assertEqual(self.state()["stage"], "requirement")
        self.flow("new", "Export CSV", "--owner", "Binh", ok=True)
        self.assertEqual(self.state("F002")["stage"], "define")
        self.assertFalse(list(self.feature_dir("F002").glob("REQ-*")))

    def test_templates_have_no_unreplaced_tokens(self):
        self.flow("new", "X", "--owner", "Chi", "--req", ok=True)
        for p in self.feature_dir().iterdir():
            self.assertNotIn("[[", p.read_text(encoding="utf-8"), p.name)

    def test_doc_creates_missing_and_never_overwrites(self):
        self.flow("new", "X", "--owner", "Chi", ok=True)
        self.flow("doc", "F001", "PLAN", ok=True)
        self.write("PLAN.md", "mine")
        r = self.flow("doc", "F001", "PLAN", ok=True)
        self.assertIn("left unchanged", r.stdout)
        self.assertEqual((self.feature_dir() / "PLAN.md").read_text(), "mine")
        self.flow("doc", "F001", "NOPE", ok=False)

    def test_entering_a_stage_creates_its_documents(self):
        self.to_stage("plan")
        self.assertTrue((self.feature_dir() / "CONTRACT.md").is_file())
        self.assertTrue((self.feature_dir() / "PLAN.md").is_file())

    # ---------- who may record a gate ----------

    def test_ai_and_unknown_people_cannot_record_gates(self):
        self.flow("new", "X", "--owner", "Chi", "--req", ok=True)
        self.confirm_req()
        self.assertIn("never approves", self.flow("gate", "F001", "--result", "PASS", "--by", "AI", ok=False).stderr)
        self.assertIn("not in TEAM.md", self.flow("gate", "F001", "--result", "PASS", "--by", "Zed", ok=False).stderr)
        self.assertEqual(self.state()["stage"], "requirement")

    def test_no_readable_member_list_blocks_every_gate(self):
        """A renamed / translated heading or a missing TEAM.md must not turn the approver check off."""
        self.flow("new", "X", "--owner", "Chi", "--req", ok=True)
        self.confirm_req()
        team = self.ai / "TEAM.md"
        original = team.read_text(encoding="utf-8")
        before = (self.feature_dir() / "STATE.md").read_text(encoding="utf-8")
        for case, text in {"heading": original.replace("## 2. Members & roles", "## 2. Thành viên & vai trò"),
                           "empty table": re.sub(r"^\| (An|Binh|Chi) .*\n", "", original, flags=re.M),
                           "no file": None}.items():
            with self.subTest(case):
                self.assertNotEqual(text, original)
                team.unlink() if text is None else team.write_text(text, encoding="utf-8")
                for by in ("Zed", "Chi"):
                    r = self.flow("gate", "F001", "--result", "PASS", "--by", by, ok=False)
                    self.assertIn("no members found in TEAM.md", r.stderr)
                self.assertEqual((self.feature_dir() / "STATE.md").read_text(encoding="utf-8"), before)
        team.write_text(original, encoding="utf-8")
        self.flow("gate", "F001", "--result", "PASS", "--by", "Chi", ok=True)

    def test_translated_table_header_is_not_a_member(self):
        self.flow("new", "X", "--owner", "Chi", "--req", ok=True)
        self.confirm_req()
        self.replace(self.ai / "TEAM.md", "| Name  |", "| Tên   |")
        self.assertIn("not in TEAM.md", self.flow("gate", "F001", "--result", "PASS", "--by", "Tên", ok=False).stderr)
        self.flow("gate", "F001", "--result", "PASS", "--by", "Chi", ok=True)

    def test_hard_gate_needs_approved(self):
        self.to_stage("plan")
        self.write("CONTRACT.md", "# CONTRACT\nN/A — none\n")
        self.write("PLAN.md", PLAN_OK)
        self.add_tasks()
        for res in ("PASS", "WAIVED"):
            r = self.flow("gate", "F001", "--result", res, "--by", "An", "--note", "x", ok=False)
            self.assertIn("HARD gate", r.stderr)
        self.flow("gate", "F001", "--result", "APPROVED", "--by", "An", ok=True)
        self.assertEqual(self.state()["stage"], "build")

    def test_hard_gate_approval_refused_while_checks_fail(self):
        self.to_stage("plan")
        self.flow("gate", "F001", "--result", "APPROVED", "--by", "An", ok=False)
        self.assertEqual(self.state()["stage"], "plan")

    def test_soft_gate_waiver_needs_reason_and_is_logged(self):
        self.flow("new", "X", "--owner", "Chi", ok=True)
        self.flow("gate", "F001", "--result", "PASS", "--by", "Chi", ok=False)
        self.flow("gate", "F001", "--result", "WAIVED", "--by", "Chi", ok=False)  # no note
        self.flow("gate", "F001", "--result", "WAIVED", "--by", "Chi", "--note", "spike, spec later", ok=True)
        self.assertEqual(self.state()["stage"], "plan")
        self.assertIn("| define | WAIVED | Chi | spike, spec later |", (self.feature_dir() / "STATE.md").read_text())

    # ---------- stage checks ----------

    def test_requirement_needs_verbatim_and_client_confirmation(self):
        self.flow("new", "X", "--owner", "Chi", "--req", ok=True)
        out = self.flow("check", "F001", ok=False).stdout
        self.assertIn("❌ verbatim request recorded", out)
        self.assertIn("❌ client confirmed = yes (now: pending)", out)
        self.confirm_req()
        self.flow("check", "F001", ok=True)

    def test_define_blocks_placeholders_open_questions_and_missing_risk(self):
        self.to_stage("define")
        self.assertIn("has no placeholders (found:", self.flow("check", "F001", ok=False).stdout)
        self.write("SPEC.md", SPEC_OK.replace("- [x] Which", "- [ ] Which"))
        self.assertIn("❌ no open questions (1 unchecked)", self.flow("check", "F001", ok=False).stdout)
        self.write("SPEC.md", SPEC_OK.replace("Level: medium", "Level: ?"))
        self.assertIn("❌ risk level set", self.flow("check", "F001", ok=False).stdout)
        self.write("SPEC.md", SPEC_OK.replace("REQ-001", "REQ-xxx"))
        self.assertIn("❌ SPEC links REQ-001", self.flow("check", "F001", ok=False).stdout)
        self.write("SPEC.md", SPEC_OK)
        self.flow("gate", "F001", "--result", "PASS", "--by", "Chi", ok=True)
        self.assertEqual(self.state()["risk"], "medium")  # synced from SPEC

    def test_placeholders_ignored_in_comments_and_code(self):
        self.to_stage("define")
        self.write("SPEC.md", SPEC_OK + "\n<!-- <hint> -->\nUse `<Button>` and\n```\n<div>\n```\n<br>\n")
        self.flow("check", "F001", ok=True)

    def test_plan_requires_ac_coverage_progress_rows_and_readiness(self):
        self.to_stage("plan")
        self.write("CONTRACT.md", "# CONTRACT\nN/A — none\n")
        self.write("PLAN.md", PLAN_OK.replace("| AC-2 |", "| — |").replace("- [x] QA", "- [ ] QA"))
        out = self.flow("check", "F001", ok=False).stdout
        self.assertIn("❌ every AC covered by a task (missing: AC-2)", out)
        self.assertIn("❌ every task has a row in progress.md (missing: F001-1, F001-2)", out)
        self.assertIn("❌ readiness confirmed (1 unticked)", out)

    def test_build_requires_all_tasks_closed(self):
        self.to_stage("build")
        self.add_tasks("✅", "🟡")
        self.assertIn("(open: F001-2)", self.flow("check", "F001", ok=False).stdout)
        self.add_tasks("⛔", "⛔")
        self.assertIn("❌ at least one task ✅", self.flow("check", "F001", ok=False).stdout)
        self.add_tasks("✅", "⛔")
        self.flow("check", "F001", ok=True)

    def test_test_requires_every_ac_pass_and_fail_goes_back_to_build(self):
        self.to_stage("test")
        self.write("TEST-REPORT.md", TEST_OK.replace("| AC-2 | unit auth.test \"AC-2\" | PASS | run 1 |\n", ""))
        self.assertIn("(missing: AC-2)", self.flow("check", "F001", ok=False).stdout)
        self.write("TEST-REPORT.md", TEST_OK.replace("| PASS | run 1 |\n", "| NOT RUN | no env |\n", 1))
        self.assertIn("AC-1=NOT RUN", self.flow("check", "F001", ok=False).stdout)
        self.flow("gate", "F001", "--result", "REJECTED", "--back-to", "ship", "--by", "Chi", "--note", "x", ok=False)
        self.flow("gate", "F001", "--result", "REJECTED", "--back-to", "build", "--by", "Chi", "--note", "AC-1 not run", ok=True)
        self.assertEqual(self.state()["stage"], "build")

    def test_review_blocks_open_must_fix_missing_verdict_and_unmet_ac(self):
        self.to_stage("review")
        self.write("REVIEW-REPORT.md", REVIEW_OK.replace("| Fixed | abc123 |", "| Accepted risk | |"))
        self.assertIn("❌ no open must-fix (R-1)", self.flow("check", "F001", ok=False).stdout)
        self.write("REVIEW-REPORT.md", REVIEW_OK.replace("| Won't fix |", "| maybe |"))
        self.assertIn("(missing: R-2)", self.flow("check", "F001", ok=False).stdout)
        self.write("REVIEW-REPORT.md", REVIEW_OK.replace("| AC-2 | met |", "| AC-2 | partial |"))
        self.assertIn("(not met / missing: AC-2)", self.flow("check", "F001", ok=False).stdout)
        self.write("REVIEW-REPORT.md", REVIEW_OK)
        self.flow("check", "F001", ok=True)

    def test_test_pass_without_evidence_is_blocked(self):
        self.to_stage("test")
        for empty in ("", "—", "OK", "PASS"):
            self.write("TEST-REPORT.md", TEST_OK.replace("| PASS | run 1 |", f"| PASS | {empty} |", 1))
            self.assertIn("❌ every PASS has evidence (empty: AC-1)", self.flow("check", "F001", ok=False).stdout, empty)
        self.flow("gate", "F001", "--result", "PASS", "--by", "Chi", ok=False)
        self.write("TEST-REPORT.md", TEST_OK.replace("| PASS | run 1 |", "| PASS |", 1))  # column left out
        self.assertIn("(empty: AC-1)", self.flow("check", "F001", ok=False).stdout)
        self.write("TEST-REPORT.md", TEST_OK)
        self.flow("check", "F001", ok=True)

    def test_review_needs_location_per_ac_and_note_per_closed_must(self):
        self.to_stage("review")
        self.write("REVIEW-REPORT.md", REVIEW_OK.replace("| met | api/auth.ts:22 |", "| met | |"))
        self.assertIn("(empty: AC-2)", self.flow("check", "F001", ok=False).stdout)
        for verdict in ("Fixed", "False positive"):
            self.write("REVIEW-REPORT.md", REVIEW_OK.replace("| Fixed | abc123 |", f"| {verdict} | |"))
            self.assertIn("(empty: R-1)", self.flow("check", "F001", ok=False).stdout, verdict)
        self.write("REVIEW-REPORT.md", REVIEW_OK.replace("| Won't fix | style only |", "| Won't fix | |"))  # nit: note optional
        self.flow("check", "F001", ok=True)

    def test_ship_requires_changelog_entry(self):
        self.to_stage("ship")
        self.assertIn("❌ CHANGELOG.md has an entry for F001", self.flow("check", "F001", ok=False).stdout)
        # the commented example in the template must not count
        self.assertIn("[F001]", (self.ai / "CHANGELOG.md").read_text())  # only inside the template's comment

    def test_full_lifecycle_reaches_done_with_complete_gate_log(self):
        self.to_stage("done")
        self.assertEqual(self.state()["stage"], "done")
        log = (self.feature_dir() / "STATE.md").read_text()
        for stage, res in [("requirement", "PASS"), ("define", "PASS"), ("plan", "APPROVED"), ("build", "PASS"),
                           ("test", "PASS"), ("review", "APPROVED"), ("ship", "APPROVED"), ("learn", "PASS")]:
            self.assertIn(f"| {stage} | {res} |", log)
        self.assertIn("nothing to check", self.flow("check", "F001", ok=False).stderr)

    # ---------- board / drop ----------

    def test_board_json_counts_tasks_and_flags_stale(self):
        self.to_stage("build")
        self.add_tasks("✅", "🟡")
        self.flow("new", "Old one", "--owner", "Binh", ok=True)
        self.replace(self.feature_dir("F002") / "STATE.md", f"updated: {TODAY}", "updated: 2000-01-01")
        rows = {r["id"]: r for r in json.loads(self.flow("board", "--json", ok=True).stdout)}
        self.assertEqual((rows["F001"]["tasks_done"], rows["F001"]["tasks_total"]), (1, 2))
        self.assertEqual(rows["F001"]["next_gate"], "03 build")
        self.assertTrue(rows["F002"]["stale"])
        self.assertFalse(rows["F001"]["stale"])
        self.assertIn("⚠ stale", self.flow("board", ok=True).stdout)

    def test_drop_hides_feature_from_default_board(self):
        self.flow("new", "X", "--owner", "Chi", ok=True)
        self.flow("drop", "F001", "--by", "Chi", "--note", "client cancelled", ok=True)
        self.assertEqual(self.state()["stage"], "dropped")
        self.assertIn("No features yet", self.flow("board", ok=True).stdout)
        self.assertIn("F001", self.flow("board", "--all", ok=True).stdout)

    # ---------- size: lite merges gates ----------

    def nxt(self, fid: str = "F001") -> dict:
        return json.loads(self.flow("next", fid, "--json", ok=True).stdout)

    def test_lite_happy_path_has_three_gates_and_two_approvals(self):
        self.flow("new", "Small thing", "--owner", "Chi", "--size", "lite", ok=True)
        self.assertEqual(sorted(p.name for p in self.feature_dir().iterdir()), ["PLAN.md", "SPEC.md", "STATE.md"])
        self.assertEqual(self.state()["size"], "lite")
        self.write("SPEC.md", SPEC_OK.replace("requirement: REQ-001", "requirement: none — internal by Chi"))
        self.write("PLAN.md", PLAN_OK)
        self.add_tasks()
        # Define+Plan is one HARD gate; CONTRACT is optional in lite
        self.assertIn("HARD gate", self.flow("gate", "F001", "--result", "PASS", "--by", "An", ok=False).stderr)
        self.assertEqual(self.nxt()["action"], "await_approval")
        self.assertEqual(self.nxt()["approver"], "Tech Lead")
        self.flow("gate", "F001", "--result", "APPROVED", "--by", "An", ok=True)
        self.assertEqual(self.state()["stage"], "build")
        self.assertFalse((self.feature_dir() / "CONTRACT.md").exists())
        self.add_tasks("✅", "✅")
        self.assertEqual(self.nxt()["action"], "record_pass")
        self.flow("gate", "F001", "--result", "PASS", "--by", "An", ok=True)
        self.assertTrue((self.feature_dir() / "TEST-REPORT.md").is_file())
        self.assertTrue((self.feature_dir() / "REVIEW-REPORT.md").is_file())
        # Test+Review: one soft gate running both stages' checks
        self.write("TEST-REPORT.md", TEST_OK)
        out = self.flow("check", "F001", ok=False).stdout
        self.assertIn("[review]", out)
        self.write("REVIEW-REPORT.md", REVIEW_OK)
        self.flow("gate", "F001", "--result", "PASS", "--by", "Chi", ok=True)
        self.assertEqual(self.state()["stage"], "ship")
        self.assertTrue((self.feature_dir() / "RETRO.md").is_file())
        # Ship+Learn: CHANGELOG and RETRO, hard gate, closes the feature
        self.replace(self.ai / "CHANGELOG.md", "## [Unreleased]", "## [Unreleased]\n- [F001] Small thing")
        out = self.flow("check", "F001", ok=False).stdout
        self.assertIn("[learn]", out)
        self.assertIn("gate 01 define+plan passed (APPROVED)", out)
        self.write("RETRO.md", RETRO_OK)
        self.assertEqual(self.nxt()["approver"], "CTL / PM")
        self.flow("gate", "F001", "--result", "APPROVED", "--by", "Chi", ok=True)
        self.assertEqual(self.state()["stage"], "done")
        self.assertEqual(self.nxt()["action"], "none")
        log = (self.feature_dir() / "STATE.md").read_text()
        for stage, res in [("define", "APPROVED"), ("build", "PASS"), ("test", "PASS"), ("ship", "APPROVED")]:
            self.assertIn(f"| {stage} | {res} |", log)
        self.assertNotIn("| plan |", log)
        self.assertNotIn("| review |", log)

    def test_lite_define_gate_runs_plan_checks_and_rejects_unknown_back_stage(self):
        self.flow("new", "Small", "--owner", "Chi", "--size", "lite", ok=True)
        self.write("SPEC.md", SPEC_OK.replace("requirement: REQ-001", "requirement: none"))
        out = self.flow("check", "F001", ok=False).stdout
        self.assertIn("[plan] PLAN.md has no placeholders", out)
        self.assertNotIn("CONTRACT", out)
        self.assertEqual(self.nxt()["action"], "work")
        self.assertTrue(self.nxt()["missing"])
        self.write("PLAN.md", PLAN_OK)
        self.add_tasks()
        self.flow("gate", "F001", "--result", "APPROVED", "--by", "An", ok=True)
        r = self.flow("gate", "F001", "--result", "REJECTED", "--back-to", "plan", "--by", "An", "--note", "x", ok=False)
        self.assertIn("lite", r.stderr)
        self.flow("gate", "F001", "--result", "REJECTED", "--back-to", "define", "--by", "An", "--note", "scope", ok=True)
        self.assertEqual(self.state()["stage"], "define")

    def test_size_change_only_before_build(self):
        self.to_stage("plan")  # full feature at plan
        self.flow("size", "F001", "full", "--by", "Chi", "--note", "x", ok=False)  # same size
        self.flow("size", "F001", "lite", "--by", "AI", "--note", "x", ok=False)
        self.flow("size", "F001", "lite", "--by", "Chi", "--note", "only 1 MD", ok=True)
        st = self.state()
        self.assertEqual((st["size"], st["stage"]), ("lite", "define"))  # lite has no separate plan stage
        self.assertIn("| size | full → lite | Chi | only 1 MD |", (self.feature_dir() / "STATE.md").read_text())
        self.flow("size", "F001", "full", "--by", "Chi", "--note", "grew", ok=True)
        self.assertEqual(self.state()["stage"], "define")
        # full again: define is a soft gate
        self.write("SPEC.md", SPEC_OK)
        self.flow("gate", "F001", "--result", "PASS", "--by", "Chi", ok=True)
        self.write("CONTRACT.md", "# CONTRACT\nN/A — none\n")
        self.write("PLAN.md", PLAN_OK)
        self.add_tasks()
        self.flow("gate", "F001", "--result", "APPROVED", "--by", "An", ok=True)
        r = self.flow("size", "F001", "lite", "--by", "Chi", "--note", "x", ok=False)
        self.assertIn("only before Build", r.stderr)

    def test_old_features_without_size_are_full_and_board_shows_size(self):
        self.flow("new", "Old", "--owner", "Chi", ok=True)
        state = self.feature_dir() / "STATE.md"
        state.write_text(re.sub(r"^size:.*\n", "", state.read_text(), flags=re.M))
        self.assertNotIn("size:", state.read_text())
        rows = json.loads(self.flow("board", "--json", ok=True).stdout)
        self.assertEqual(rows[0]["size"], "full")
        self.assertEqual(rows[0]["next_gate"], "01 define")
        self.assertIn("| full |", self.flow("board", ok=True).stdout)

    # ---------- archive of finished tasks ----------

    def set_rows(self, **status: str) -> Path:
        """Set the status of the template's sample rows A-1, A-2, B-1 (keyword A_1="✅")."""
        p = self.ai / "tasks" / "main" / "progress.md"
        text = p.read_text(encoding="utf-8")
        for key, st in status.items():
            tid = key.replace("_", "-")
            text, n = re.subn(rf"^(\| {re.escape(tid)} \| [^|]*\| )\S+( \|)", rf"\g<1>{st}\2", text, flags=re.M)
            self.assertEqual(n, 1, tid)
        p.write_text(text, encoding="utf-8")
        return p

    def log(self, tid: str, date: str) -> Path:
        d = self.ai / "tasks" / "main" / "log"
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{tid}.md"
        f.write_text(f"# {tid}\n\n## Commits\n\n| {date} 10:00 | An | `abc` | work | 1 | `b` |\n", encoding="utf-8")
        return f

    def counts(self) -> dict:
        return json.loads(self.flow("counts", "--json", ok=True).stdout)

    def test_archive_moves_old_finished_rows_and_logs_only(self):
        prog = self.set_rows(A_1="✅", A_2="🟡", B_1="✅")
        self.log("A-1", "2000-01-01")
        self.log("B-1", TODAY)  # finished recently → stays visible
        before = self.counts()
        r = self.flow("archive", "--dry-run", ok=True)
        self.assertIn("1 row(s) to move", r.stdout)
        self.assertIn("A-1", prog.read_text())  # dry run changed nothing
        self.flow("archive", ok=True)
        text = prog.read_text()
        self.assertNotIn("| A-1 |", text)
        self.assertIn("| A-2 |", text)
        self.assertIn("| B-1 |", text)
        arch = (self.ai / "tasks" / "main" / "progress-archive.md").read_text()
        self.assertRegex(arch, r"### A — .*\n\n\| ID .*\n\| --- .*\n\| A-1 \|")
        self.assertTrue((self.ai / "tasks/main/log/archive/A-1.md").is_file())
        self.assertFalse((self.ai / "tasks/main/log/A-1.md").exists())
        after = self.counts()
        self.assertEqual(before["total"], after["total"])  # archived rows still counted
        self.assertEqual(after["archived_rows"], 1)
        self.assertIn("A-1", after["done_ids"])
        self.assertIn("0 row(s) to move", self.flow("archive", ok=True).stdout)  # idempotent

    def test_counts_keep_groups_with_same_prefix_apart_in_document_order(self):
        p = self.ai / "tasks/main/progress.md"
        text = p.read_text(encoding="utf-8")
        text = re.sub(r"^### A — .*$", "### Wave 1 — Nhánh A: Product", text, count=1, flags=re.M)
        text = re.sub(r"^### B — .*$", "### Wave 1 — Nhánh B: Business", text, count=1, flags=re.M)
        p.write_text(text, encoding="utf-8")
        self.set_rows(A_1="✅", A_2="✅", B_1="🟡")
        self.log("A-1", "2000-01-01")
        self.log("A-2", "2000-01-01")
        self.flow("archive", ok=True)  # group "Nhánh A" now has rows only in the archive
        groups = self.counts()["groups"]
        self.assertEqual(list(groups), ["Wave 1 — Nhánh A: Product", "Wave 1 — Nhánh B: Business"])
        self.assertEqual(groups["Wave 1 — Nhánh A: Product"]["by_status"], {"✅": 2})
        self.assertEqual(groups["Wave 1 — Nhánh A: Product"]["archived"], 2)
        self.assertEqual(groups["Wave 1 — Nhánh B: Business"]["by_status"], {"🟡": 1})
        self.assertIn("### Wave 1 — Nhánh A: Product", (self.ai / "tasks/main/progress-archive.md").read_text())
        self.flow("reopen", "A-1", "--by", "An", "--note", "x", ok=True)  # back under the right group
        prog = p.read_text(encoding="utf-8")
        self.assertLess(prog.index("Nhánh A"), prog.index("| A-1 |"))
        self.assertLess(prog.index("| A-1 |"), prog.index("Nhánh B"))

    def test_archive_appends_to_existing_group(self):
        self.set_rows(A_1="✅")
        self.flow("archive", ok=True)
        self.set_rows(A_2="⛔")
        self.flow("archive", ok=True)
        arch = (self.ai / "tasks" / "main" / "progress-archive.md").read_text()
        self.assertEqual(arch.count("### A — "), 1)
        self.assertRegex(arch, r"\| A-1 \|.*\n\| A-2 \|")
        self.assertEqual(self.counts()["archived_rows"], 2)

    def test_archive_keeps_feature_tasks_until_feature_done(self):
        self.to_stage("learn")
        self.assertIn("kept 2 of features not done yet", self.flow("archive", ok=True).stdout)
        self.write("RETRO.md", RETRO_OK)
        self.flow("gate", "F001", "--result", "PASS", "--by", "Chi", ok=True)
        self.flow("archive", ok=True)
        self.assertNotIn("| F001-1 |", (self.ai / "tasks/main/progress.md").read_text())
        rows = {r["id"]: r for r in json.loads(self.flow("board", "--all", "--json", ok=True).stdout)}
        self.assertEqual((rows["F001"]["tasks_done"], rows["F001"]["tasks_total"]), (2, 2))  # board reads the archive

    def test_hook_reopens_archived_task_log(self):
        self.set_rows(A_1="✅")
        self.log("A-1", "2000-01-01")
        self.flow("archive", ok=True)
        repo = Path(self.dir.name) / "repo"
        repo.mkdir()
        git = lambda *a: subprocess.run(["git", "-c", "user.name=An", "-c", "user.email=a@example.com", *a],
                                        cwd=repo, capture_output=True, text=True, check=True)
        git("init", "-q", "-b", "main")
        (repo / "f.txt").write_text("x")
        git("add", "f.txt")
        git("commit", "-q", "-m", "fix: follow-up", "-m", "Task: A-1")
        r = subprocess.run(["bash", str(self.ws / "scripts/hooks/post-commit")], cwd=repo, capture_output=True, text=True,
                           env={"PATH": "/usr/bin:/bin:/usr/local/bin", "GIT_AUTHOR_NAME": "An", "HOME": str(repo)})
        log = self.ai / "tasks/main/log/A-1.md"
        self.assertTrue(log.is_file(), r.stderr)
        self.assertFalse((self.ai / "tasks/main/log/archive/A-1.md").exists())
        self.assertIn("was archived", r.stderr)
        self.assertIn("fix: follow-up", log.read_text())
        self.assertIn("2000-01-01", log.read_text())  # old timeline kept

    # ---------- more work on a finished task ----------

    def archive_a1(self, old_date: str = "2000-01-01") -> None:
        self.set_rows(A_1="✅")
        self.log("A-1", old_date)
        self.flow("archive", ok=True)

    def progress(self) -> str:
        return (self.ai / "tasks/main/progress.md").read_text()

    def archive_text(self) -> str:
        return (self.ai / "tasks/main/progress-archive.md").read_text()

    def test_reopen_active_finished_task(self):
        self.set_rows(A_1="✅")
        self.flow("reopen", "A-1", "--by", "An", "--note", "typo in label", ok=True)
        self.assertRegex(self.progress(), r"\| A-1 \| [^|]*\| 🟡 \|")
        log = (self.ai / "tasks/main/log/A-1.md").read_text()
        self.assertIn(f"- [{TODAY}] An: ✅ → 🟡 reopened — typo in label", log)
        self.assertIn("## Commits", log)  # created with the hook layout

    def test_reopen_archived_task_restores_row_and_single_log(self):
        self.archive_a1()
        self.flow("reopen", "A-1", "--by", "An", "--note", "fix before release", ok=True)
        self.assertNotIn("| A-1 |", self.archive_text())
        prog = self.progress()
        self.assertRegex(prog, r"### A — [^\n]*\n\n\| ID .*\n\| --- .*\n(\| A-\d .*\n)*\| A-1 \| [^|]*\| 🟡 \|")
        self.assertLess(prog.index("| A-1 |"), prog.index("### B"))  # back in its own group
        log_dir = self.ai / "tasks/main/log"
        self.assertFalse((log_dir / "archive/A-1.md").exists())
        log = (log_dir / "A-1.md").read_text()
        self.assertIn("2000-01-01", log)
        self.assertIn("reopened — fix before release", log)
        self.assertEqual(self.counts()["archived_rows"], 0)

    def test_reopen_creates_missing_group(self):
        self.archive_a1()
        p = self.ai / "tasks/main/progress.md"
        p.write_text(re.sub(r"### A — .*?(?=### B)", "", p.read_text(), flags=re.S))  # group A gone
        self.flow("reopen", "A-1", "--by", "An", "--note", "x", ok=True)
        prog = self.progress()
        self.assertRegex(prog, r"### A — [^\n]*\n\n\| ID .*\n\| --- .*\n\| A-1 \|")
        self.assertLess(prog.index("| A-1 |"), prog.index("## 3."))

    def test_reopen_after_hook_restored_log_keeps_one_timeline(self):
        self.archive_a1()
        log_dir = self.ai / "tasks/main/log"
        (log_dir / "archive/A-1.md").rename(log_dir / "A-1.md")  # what the hook does on a new commit
        with open(log_dir / "A-1.md", "a") as fh:
            fh.write(f"| {TODAY} 09:00 | An | `def` | follow-up | 1 | `b` |\n")
        self.flow("reopen", "A-1", "--by", "An", "--note", "x", ok=True)
        log = (log_dir / "A-1.md").read_text()
        self.assertEqual(log.count("# A-1"), 1)
        self.assertIn("follow-up", log)
        self.assertIn("2000-01-01", log)

    def test_reopen_refusals(self):
        self.set_rows(A_2="🟡")
        self.assertIn("already open", self.flow("reopen", "A-2", "--by", "An", "--note", "x", ok=False).stderr)
        self.assertIn("not found", self.flow("reopen", "Z-9", "--by", "An", "--note", "x", ok=False).stderr)
        self.set_rows(A_1="✅")
        self.flow("reopen", "A-1", "--by", "AI", "--note", "x", ok=False)
        self.flow("reopen", "A-1", "--by", "An", ok=False)  # --note required

    def test_reopen_refused_for_done_feature_allowed_before(self):
        self.to_stage("test")
        self.flow("reopen", "F001-1", "--by", "An", "--note", "AC-1 edge case", ok=True)  # feature still open
        self.add_tasks("✅", "✅")
        self.to_stage_continue_to_done()
        r = self.flow("reopen", "F001-1", "--by", "An", "--note", "bug after release", ok=False)
        self.assertIn("never reopen", r.stderr)
        self.assertIn("Refs: F001-1", r.stderr)

    def to_stage_continue_to_done(self):
        for name, prepare, gate in [
            ("test", lambda: self.write("TEST-REPORT.md", TEST_OK), ["--result", "PASS", "--by", "Chi"]),
            ("review", lambda: self.write("REVIEW-REPORT.md", REVIEW_OK), ["--result", "APPROVED", "--by", "Binh"]),
            ("ship", lambda: self.replace(self.ai / "CHANGELOG.md", "## [Unreleased]", "## [Unreleased]\n- [F001] x"),
             ["--result", "APPROVED", "--by", "Chi"]),
            ("learn", lambda: self.write("RETRO.md", RETRO_OK), ["--result", "PASS", "--by", "Chi"]),
        ]:
            self.assertEqual(self.state()["stage"], name)
            prepare()
            self.flow("gate", "F001", *gate, ok=True)

    def test_reopen_then_finish_again_archives_one_merged_log(self):
        self.archive_a1()
        self.flow("reopen", "A-1", "--by", "An", "--note", "second round", ok=True)
        self.set_rows(A_1="✅")
        self.flow("archive", "--keep-days", "0", ok=True)
        arch = self.archive_text()
        self.assertEqual(arch.count("| A-1 |"), 1)
        log = (self.ai / "tasks/main/log/archive/A-1.md").read_text()
        self.assertIn("2000-01-01", log)
        self.assertIn("second round", log)
        self.assertFalse((self.ai / "tasks/main/log/A-1.md").exists())


class SkillFrontmatterTest(unittest.TestCase):
    """Skill / agent frontmatter stays valid YAML and cheap (descriptions load in every session)."""

    def test_frontmatter_is_safe_and_short(self):
        files = list((ROOT / "template/overlay/.claude/skills").glob("*/SKILL.md")) + \
            list((ROOT / "template/overlay/.claude/agents").glob("*.md"))
        self.assertGreaterEqual(len(files), 13)
        for f in files:
            fm = f.read_text(encoding="utf-8").split("---")[1]
            fields = dict(re.findall(r"^([\w-]+): (.*)$", fm, flags=re.M))
            desc = fields.get("description", "")
            with self.subTest(file=f.relative_to(ROOT)):
                self.assertTrue(fields.get("name") and desc)
                self.assertLessEqual(len(desc), 350, "description too long: it is loaded in every session")
                self.assertNotIn(": ", desc, "': ' breaks an unquoted YAML scalar")
                self.assertFalse(desc[0] in "[{&*!|>'\"%@`", "description starts with a YAML indicator")
                hint = fields.get("argument-hint", "")
                if hint:
                    self.assertTrue(hint[0] in "'\"" or hint[0] not in "[{", "quote argument-hint starting with [ or {")
                if f.name == "SKILL.md":   # Agent Skills standard: other tools reject or ignore anything else
                    name = fields["name"].replace("{{PREFIX}}", "pj")
                    self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
                    self.assertEqual(name, f.parent.name.replace("__PREFIX__", "pj"), "name must match the folder")
                    self.assertNotIn("$ARGUMENTS", f.read_text(encoding="utf-8"), "only Claude Code replaces it")


if __name__ == "__main__":
    unittest.main()

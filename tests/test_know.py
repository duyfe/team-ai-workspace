"""Tests for template/overlay/.ai/scripts/know.py (knowledge layer: YAML subset, checks, index).

Builds a real workspace with init.sh once, copies it for every test, writes a small knowledge
folder and drives know.py through its CLI. Stdlib only:

    python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KNOW_PY = ROOT / "template" / "overlay" / ".ai" / "scripts" / "know.py"
TODAY = dt.date.today()

_spec = importlib.util.spec_from_file_location("know", KNOW_PY)
know = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(know)

META = """project: demo
components:
  web:
    repo_url: example/demo-web
    primary_devs: [An]
"""

ARCH = """---
title: Web architecture
component: web
scope: architecture
summary: Static site on Cloud Run behind IAP; contact form posts to the API.
updated: {today}
environments:
  dev:
    runtime: cloud-run
    deploy: github-actions
    access_control: iap
  prod:
    runtime: cloud-run
    deploy: github-actions
    access_control: public
secrets:
  - name: contact-api-key
    location: secret-manager
    env_var: CONTACT_API_KEY
    envs: [prod]
tags: [web]
verification:
  status: unverified
---
**TL;DR:** Static site.

# Web architecture
"""

DOMAIN = """---
title: Domain
component: project
scope: domain
summary: Members, bookings and the rules between them.
updated: {today}
verification:
  status: verified
  verified_by: An
  verified_at: {today}
---
# Domain
"""

ADR = """---
title: Use Cloud Run for the web
date: {date}
status: {status}
type: architecture
summary: Cloud Run instead of GAE because it scales to zero and the team knows it.
affects: [web]
---
# ADR
"""


class KnowTest(unittest.TestCase):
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
        self.k = self.ai / "knowledge"
        shutil.rmtree(self.k / "demo-app")                 # template sample content → a known fixture
        shutil.rmtree(self.k / "decisions")
        self.write("_meta.yaml", META)
        self.write("web/architecture.md", ARCH.format(today=TODAY))
        self.write("domain.md", DOMAIN.format(today=TODAY))
        self.write("decisions/2026-01-05-cloud-run.md", ADR.format(date=TODAY, status="accepted"))

    def tearDown(self) -> None:
        self.dir.cleanup()

    # ---------- helpers ----------

    def write(self, rel: str, text: str) -> Path:
        p = self.k / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def know(self, *args: str, code: int | None = 0) -> subprocess.CompletedProcess:
        r = subprocess.run([sys.executable, str(self.ai / "scripts" / "know.py"), *args], capture_output=True, text=True)
        if code is not None:
            self.assertEqual(r.returncode, code, f"know.py {' '.join(args)} → {r.returncode}\n{r.stdout}\n{r.stderr}")
        return r

    # ---------- YAML subset ----------

    def test_parser_supported_subset(self):
        text = ("a: 1\nb: [x, 'y z', {k: v, l: [1, 2]}]\nc:\n  d: e # comment\n  f:\n    - g\n    - name: h\n"
                "      loc: i\nl:\n- m\n- n\nq: 'it''s # kept'\nm: \"multi\n  line\"\nfold: >-\n  one\n  two\n\n"
                "  para\nlit: |\n  x\n  y\nt:\n  [\n    p,\n    r,\n  ]\nurl: https://example.com/a?b=1\n")
        self.assertEqual(know.parse_yaml(text), {
            "a": 1, "b": ["x", "y z", {"k": "v", "l": [1, 2]}], "c": {"d": "e", "f": ["g", {"name": "h", "loc": "i"}]},
            "l": ["m", "n"], "q": "it's # kept", "m": "multi line", "fold": "one two\npara", "lit": "x\ny\n",
            "t": ["p", "r"], "url": "https://example.com/a?b=1"})

    def test_parser_rejects_unsupported_with_line(self):
        cases = {"a: 1\nb: &x 2": 2, "a: 1\nb: *x": 2, "a:\n\tb: 1": 2, "a: b: c": 1, "a: 1\na: 2": 2,
                 "a: |2\n  x": 1, "a: [1, 2": 1, "a: 'open": 1, "a:\n  b: 1\n c: 2": 3}
        for text, line in cases.items():
            with self.subTest(text=text):
                with self.assertRaises(know.YamlError) as cm:
                    know.parse_yaml(text)
                self.assertEqual(cm.exception.line, line)

    def test_parser_line_numbers_are_absolute_in_frontmatter(self):
        self.write("web/bad.md", "---\ntitle: x\ncomponent: web\nbad: &a 1\n---\n")
        r = self.know("check", code=1)
        self.assertIn("knowledge/web/bad.md:4: anchors", r.stdout)

    # ---------- check ----------

    def test_valid_knowledge_passes(self):
        r = self.know("check")
        self.assertIn("check: 0 error(s), 0 warning(s)", r.stdout)

    def test_unknown_vocabulary_value_then_local_vocabulary(self):
        self.write("web/architecture.md", ARCH.format(today=TODAY).replace("runtime: cloud-run\n    deploy: github-actions\n    access_control: iap",
                                                                         "runtime: cloudrun\n    deploy: github-actions\n    access_control: iap"))
        r = self.know("check", code=1)
        self.assertRegex(r.stdout, r"knowledge/web/architecture\.md:\d+: runtime: 'cloudrun' is not in vocabulary \[runtime\]")
        self.write("vocabulary.local.yaml", "runtime:\n  - cloudrun\n")
        self.know("check")

    def test_secret_value_blocks_check_and_index(self):
        fake = "AKIA" + "Q" * 16
        self.write("web/env-vars.md", f"---\ntitle: Env\ncomponent: web\nscope: env-vars\nsummary: Env vars.\n"
                                      f"updated: {TODAY}\nverification:\n  status: unverified\n---\nkey {fake}\n")
        r = self.know("index", code=1)
        self.assertIn("knowledge/web/env-vars.md:10: looks like a secret value", r.stdout)
        self.assertFalse((self.ai / "index" / "knowledge.md").exists())

    def test_secret_value_key_is_an_error(self):
        self.write("web/architecture.md", ARCH.format(today=TODAY).replace("    env_var: CONTACT_API_KEY", "    value: hunter2"))
        r = self.know("check", code=1)
        self.assertIn("never store a secret value", r.stdout)

    def test_verified_needs_a_team_member(self):
        self.write("domain.md", DOMAIN.format(today=TODAY).replace("verified_by: An", "verified_by: Mallory"))
        r = self.know("check", code=1)
        self.assertIn("verified_by 'Mallory' is not a member in TEAM.md", r.stdout)
        self.write("domain.md", DOMAIN.format(today=TODAY).replace("  verified_by: An\n", ""))
        self.assertIn("needs verified_by", self.know("check", code=1).stdout)

    def test_old_verification_warns(self):
        old = (TODAY - dt.timedelta(days=120)).isoformat()
        self.write("domain.md", DOMAIN.format(today=TODAY).replace(f"verified_at: {TODAY}", f"verified_at: {old}"))
        r = self.know("check")
        self.assertIn("verified 120 days ago", r.stdout)
        self.know("check", "--strict", code=1)

    def test_required_fields_and_placeholder_summary(self):
        self.write("web/tech-stack.md", f"---\ntitle: Stack\ncomponent: web\nscope: tech-stack\nsummary: TODO\n---\n")
        r = self.know("check", code=1)
        for msg in ("missing required field 'updated'", "missing required field 'verification'", "summary not filled"):
            self.assertIn(msg, r.stdout)

    def test_component_must_match_folder_and_meta(self):
        self.write("web/architecture.md", ARCH.format(today=TODAY).replace("component: web", "component: api"))
        self.assertIn("does not match its folder (expected 'web')", self.know("check", code=1).stdout)
        self.write("web/architecture.md", ARCH.format(today=TODAY))
        self.write("api/architecture.md", ARCH.format(today=TODAY).replace("component: web", "component: api"))
        r = self.know("check", code=1)
        self.assertIn("folder 'api' is not a component in _meta.yaml", r.stdout)
        self.assertIn("component 'api' is not in _meta.yaml", r.stdout)

    def test_missing_meta_is_an_error(self):
        (self.k / "_meta.yaml").unlink()
        self.assertIn("knowledge/_meta.yaml: missing", self.know("check", code=1).stdout)

    def test_file_without_frontmatter_is_warned_not_indexed(self):
        self.write("web/notes.md", "# just notes\n")
        r = self.know("index")
        self.assertIn("WARN  knowledge/web/notes.md: no frontmatter", r.stdout)
        self.assertNotIn("notes.md", (self.ai / "index" / "knowledge.md").read_text(encoding="utf-8"))

    def test_project_adr_needs_affects_and_known_components(self):
        self.write("decisions/2026-01-05-cloud-run.md", ADR.format(date=TODAY, status="accepted").replace("affects: [web]\n", ""))
        self.assertIn("project-level ADR needs 'affects", self.know("check", code=1).stdout)
        self.write("decisions/2026-01-05-cloud-run.md", ADR.format(date=TODAY, status="accepted").replace("[web]", "[mobile]"))
        self.assertIn("affects: 'mobile' is not a component", self.know("check", code=1).stdout)

    def test_component_adr_needs_no_affects(self):
        self.write("web/decisions/2026-02-01-cache.md", ADR.format(date=TODAY, status="accepted").replace("affects: [web]\n", ""))
        self.know("check")

    def test_proposed_adr_too_long_warns(self):
        old = (TODAY - dt.timedelta(days=31)).isoformat()
        self.write("decisions/2026-01-05-cloud-run.md", ADR.format(date=old, status="proposed"))
        r = self.know("check")
        self.assertIn("still proposed after 31 days", r.stdout)

    def test_superseded_and_missing_reference_warn(self):
        self.write("decisions/2026-01-05-cloud-run.md",
                   ADR.format(date=TODAY, status="superseded") + "")
        self.write("decisions/2026-03-01-gke.md", ADR.format(date=TODAY, status="accepted")
                   .replace("affects: [web]", "affects: [web]\nsupersedes: 2026-01-05-cloud-run.md\nrelated: [2025-01-01-nope]"))
        r = self.know("check")
        self.assertIn("superseded but no 'superseded_by'", r.stdout)
        self.assertIn("related: ADR '2025-01-01-nope' not found", r.stdout)
        self.assertNotIn("supersedes: ADR", r.stdout)

    def test_adr_template_is_skipped(self):
        self.write("decisions/adr-0000-template.md", "---\ntitle: ADR-XXXX\n---\n")
        self.know("check")

    # ---------- index ----------

    def test_index_written_with_one_line_per_document(self):
        self.know("index")
        ix = self.ai / "index"
        km = (ix / "knowledge.md").read_text(encoding="utf-8")
        self.assertEqual(km.count("| knowledge/"), 2)
        self.assertIn("| knowledge/domain.md | domain | verified (An, " + TODAY.isoformat() + ")", km)
        self.assertIn("| knowledge/web/architecture.md | architecture | unverified |", km)
        dm = (ix / "decisions.md").read_text(encoding="utf-8")
        self.assertIn("## Accepted — 1", dm)
        self.assertIn("Cloud Run instead of GAE", dm)
        data = json.loads((ix / "knowledge.json").read_text(encoding="utf-8"))
        self.assertEqual(data["counts"]["docs"], 2)
        self.assertEqual(data["counts"]["by_status"], {"unverified": 1, "verified": 1})
        self.assertEqual((ix / ".gitignore").read_text(), "*\n")
        self.assertIn("## Not verified — 1", (ix / "verification.md").read_text(encoding="utf-8"))

    def test_index_kept_when_check_fails(self):
        self.know("index")
        before = (self.ai / "index" / "knowledge.md").read_text(encoding="utf-8")
        self.write("web/architecture.md", ARCH.format(today=TODAY).replace("scope: architecture", "scope: nonsense"))
        r = self.know("index", code=1)
        self.assertIn("index NOT written", r.stdout)
        self.assertEqual((self.ai / "index" / "knowledge.md").read_text(encoding="utf-8"), before)

    def test_status_reports_stale_index(self):
        st = json.loads(self.know("status", "--json").stdout)
        self.assertFalse(st["index"]["exists"])
        self.know("index")
        st = json.loads(self.know("status", "--json").stdout)
        self.assertEqual(st["index"], {"exists": True, "stale": False, "generated_at": TODAY.isoformat()})
        self.write("domain.md", DOMAIN.format(today=TODAY).replace("Members, bookings", "Members"))
        st = json.loads(self.know("status", "--json").stdout)
        self.assertTrue(st["index"]["stale"])
        self.assertEqual((st["docs"], st["decisions"], st["errors"]), (2, 1, 0))

    def test_status_human_output(self):
        r = self.know("status")
        self.assertIn("knowledge: 2 document(s) (unverified 1, verified 1), 1 ADR(s)", r.stdout)
        self.assertIn("index: missing → python3 .ai/scripts/know.py index", r.stdout)

    def test_integration_typo_warns(self):
        self.write("web/architecture.md", ARCH.format(today=TODAY).replace("tags: [web]", "tags: [web]\nintegrations: [sendgrid]"))
        self.write("web/api.md", f"---\ntitle: API\ncomponent: web\nscope: api\nsummary: API.\nupdated: {TODAY}\n"
                                 f"integrations: [send-grid, slack]\nverification:\n  status: unverified\n---\n")
        self.write("domain.md", DOMAIN.format(today=TODAY).replace("scope: domain", "scope: domain\nintegrations: [slack]"))
        r = self.know("check")
        self.assertIn("resembles", r.stdout)


    # ---------- verify ----------

    def test_verify_changes_only_the_verification_block(self):
        path = self.k / "web" / "architecture.md"
        before = path.read_text(encoding="utf-8").splitlines()
        r = self.know("verify", "knowledge/web/architecture.md", "--by", "An", "--status", "verified",
                      "--against", "abc1234", "--note", 'env "prod": checked #1')
        self.assertIn("verification → verified by An against abc1234", r.stdout)
        after = path.read_text(encoding="utf-8").splitlines()
        start = before.index("verification:")
        self.assertEqual(before[:start], after[:start])
        self.assertEqual(after[start:start + 6], ["verification:", "  status: verified", "  verified_by: An",
                                                  f"  verified_at: {TODAY}", "  verified_against: abc1234",
                                                  '  notes: "env \\"prod\\": checked #1"'])
        self.assertEqual(before[start + 2:], after[start + 6:])
        fm = know.parse_yaml(know.split_frontmatter(path.read_text(encoding="utf-8"))[0])
        self.assertEqual(fm["verification"]["notes"], 'env "prod": checked #1')
        self.know("check")

    def test_verify_refuses_unknown_person_and_adrs(self):
        path = self.k / "web" / "architecture.md"
        before = path.read_text(encoding="utf-8")
        r = self.know("verify", "knowledge/web/architecture.md", "--by", "Mallory", "--status", "verified", code=1)
        self.assertIn("'Mallory' is not a member in TEAM.md", r.stderr)
        self.know("verify", "knowledge/web/architecture.md", "--by", "An", "--status", "verified", "--against", "nothex", code=1)
        self.assertEqual(path.read_text(encoding="utf-8"), before)
        r = self.know("verify", "knowledge/decisions/2026-01-05-cloud-run.md", "--by", "An", "--status", "verified", code=1)
        self.assertIn("ADRs use status", r.stderr)
        self.know("verify", "TEAM.md", "--by", "An", "--status", "verified", code=1)

    def test_verify_member_list_unreadable_or_translated(self):
        team, doc = self.ai / "TEAM.md", "knowledge/web/architecture.md"
        original = team.read_text(encoding="utf-8")
        team.write_text(original.replace("| Name  |", "| Tên   |"), encoding="utf-8")
        r = self.know("verify", doc, "--by", "Tên", "--status", "verified", code=1)     # the header is not a person
        self.assertIn("'Tên' is not a member in TEAM.md", r.stderr)
        self.know("verify", doc, "--by", "An", "--status", "verified")
        team.write_text(original.replace("## 2. Members", "## 2. Thành viên"), encoding="utf-8")
        self.know("verify", doc, "--by", "An", "--status", "verified", code=1)

    def test_verify_adds_a_missing_block(self):
        self.write("web/api.md", f"---\ntitle: API\ncomponent: web\nscope: api\nsummary: API.\nupdated: {TODAY}\n---\n# API\n")
        self.know("verify", "web/api.md", "--by", "Binh", "--status", "stale")
        text = (self.k / "web" / "api.md").read_text(encoding="utf-8")
        self.assertIn("verification:\n  status: stale\n  verified_by: Binh", text)
        self.assertTrue(text.endswith("---\n# API\n"))

    # ---------- new / find ----------

    def test_new_doc_and_adr(self):
        self.know("new", "doc", "web", "env-vars")
        doc = (self.k / "web" / "env-vars.md").read_text(encoding="utf-8")
        self.assertIn("component: web\nscope: env-vars\nsummary: TODO", doc)
        self.assertIn("summary not filled", self.know("check", code=1).stdout)
        self.know("new", "doc", "web", "env-vars", code=1)                      # never overwrites
        self.know("new", "doc", "web", "nonsense", code=1)
        self.know("new", "doc", "mobile", "api", code=1)
        self.know("new", "adr", "Cache: Redis or memory?", "--component", "web", "--feature", "F012")
        adr = next((self.k / "web" / "decisions").glob(f"{TODAY}-cache-redis-or-memory.md")).read_text(encoding="utf-8")
        fm = know.parse_yaml(know.split_frontmatter(adr)[0])
        self.assertEqual((fm["title"], fm["status"], fm["feature"]), ("Cache: Redis or memory?", "proposed", "F012"))
        self.assertNotIn("affects", fm)
        self.assertIn("# Cache: Redis or memory?\n", adr)
        self.know("new", "adr", "Split the API")
        self.know("new", "adr", "Split the API")
        names = sorted(p.name for p in (self.k / "decisions").glob(f"{TODAY}-split-the-api*.md"))
        self.assertEqual(names, [f"{TODAY}-split-the-api-2.md", f"{TODAY}-split-the-api.md"])
        fm = know.parse_yaml(know.split_frontmatter((self.k / "decisions" / names[1]).read_text(encoding="utf-8"))[0])
        self.assertEqual(fm["affects"], [])
        self.assertNotIn("feature", fm)

    def test_find_builds_the_index_and_filters(self):
        r = self.know("find", "cloud", "run")
        self.assertIn("knowledge/web/architecture.md · architecture · unverified", r.stdout)
        self.assertIn("knowledge/decisions/2026-01-05-cloud-run.md · architecture · accepted", r.stdout)
        self.assertTrue((self.ai / "index" / "knowledge.md").is_file())
        hits = json.loads(self.know("find", "--status", "verified", "--json").stdout)["hits"]
        self.assertEqual([h["path"] for h in hits], ["knowledge/domain.md"])
        self.assertIn("0 result(s) — knowledge has no entry", self.know("find", "kubernetes").stdout)


class FreshWorkspaceTest(unittest.TestCase):
    """AC-1: a workspace made by init.sh passes know.py check and indexes every sample document."""

    def test_fresh_workspace_checks_and_indexes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            r = subprocess.run(["bash", str(ROOT / "init.sh"), str(ws), "--yes", "--project", "Demo: portal",
                                "--code-repo", "demo-app"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            ai = ws / "overlay" / ".ai"
            self.assertTrue((ai / "knowledge" / "demo-app" / "architecture.md").is_file())
            self.assertFalse((ai / "decisions").exists())
            self.assertFalse((ai / "context" / "03-project" / "architecture.md").exists())
            know_py = [sys.executable, str(ai / "scripts" / "know.py")]
            r = subprocess.run(know_py + ["index"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("check: 0 error(s)", r.stdout)
            data = json.loads((ai / "index" / "knowledge.json").read_text(encoding="utf-8"))
            self.assertEqual(sorted(d["path"] for d in data["docs"]),
                             ["knowledge/demo-app/architecture.md", "knowledge/demo-app/codebase-map.md",
                              "knowledge/demo-app/tech-stack.md", "knowledge/domain.md"])
            self.assertEqual(len(data["decisions"]), 2)
            self.assertEqual(data["project"], "Demo: portal")



class WorkspaceScriptsTest(unittest.TestCase):
    """AC-14: doctor.sh reports knowledge; share.sh rebuilds the index after a pull and never commits it."""

    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.base = Path(self.dir.name)
        self.ws = self.base / "ws"
        r = subprocess.run(["bash", str(ROOT / "init.sh"), str(self.ws), "--yes", "--project", "Demo",
                            "--code-repo", "demo-app"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.ai = self.ws / "overlay" / ".ai"
        (self.base / "demo-app").mkdir()

    def tearDown(self) -> None:
        self.dir.cleanup()

    def doctor(self) -> str:
        r = subprocess.run(["bash", str(self.ws / "scripts" / "doctor.sh"), str(self.base / "demo-app")],
                           capture_output=True, text=True)
        return r.stdout

    def git(self, cwd: Path, *args: str) -> subprocess.CompletedProcess:
        r = subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", *args], cwd=cwd,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, f"git {args}: {r.stderr}")
        return r

    def test_doctor_reports_knowledge_check(self):
        self.assertIn("WARN knowledge: check: 0 error(s), 1 warning(s)", self.doctor())
        meta = self.ai / "knowledge" / "_meta.yaml"
        meta.write_text(meta.read_text(encoding="utf-8").replace('repo_url: ""', "repo_url: example/demo-app"), encoding="utf-8")
        self.assertIn("OK   knowledge: check: 0 error(s), 0 warning(s)", self.doctor())
        dom = self.ai / "knowledge" / "domain.md"
        dom.write_text(dom.read_text(encoding="utf-8").replace("scope: domain", "scope: nonsense"), encoding="utf-8")
        self.assertIn("FAIL knowledge: check: 1 error(s), 0 warning(s)", self.doctor())
        meta.unlink()
        self.assertIn("WARN knowledge: no .ai/knowledge/_meta.yaml yet", self.doctor())

    def test_share_rebuilds_index_and_never_commits_it(self):
        remote = self.base / "remote.git"
        self.git(self.base, "init", "-q", "--bare", "-b", "main", str(remote))
        self.git(self.ws, "init", "-q", "-b", "main")
        self.git(self.ws, "remote", "add", "origin", str(remote))
        self.git(self.ws, "add", "-A")
        self.git(self.ws, "commit", "-q", "-m", "init")
        self.git(self.ws, "push", "-q", "-u", "origin", "main")
        import os
        env = {**os.environ, "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.com",
               "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@example.com"}
        r = subprocess.run(["bash", str(self.ws / "scripts" / "share.sh"), str(self.base / "demo-app")],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("share: knowledge index rebuilt", r.stdout)
        self.assertTrue((self.ai / "index" / "knowledge.md").is_file())
        tracked = self.git(self.ws, "ls-files", "overlay/.ai/index").stdout
        self.assertEqual(tracked, "")
        self.assertEqual(self.git(self.ws, "status", "--porcelain").stdout, "")
        dom = self.ai / "knowledge" / "domain.md"                  # errors never fail the share
        dom.write_text(dom.read_text(encoding="utf-8").replace("scope: domain", "scope: nonsense"), encoding="utf-8")
        r = subprocess.run(["bash", str(self.ws / "scripts" / "share.sh"), str(self.base / "demo-app")],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("knowledge has errors, index not rebuilt", r.stdout)


if __name__ == "__main__":
    unittest.main()

"""Tests for bin/aiw (team-ai-workspace hub CLI). Stdlib only:

    python3 -m unittest discover -s tests -v

Each test works on a throw-away copy of the hub (its own git repo, so template versions are real).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VARS = ["--project", "Demo", "--code-repo", "demo-app", "--prefix", "dm", "--track", "phase1"]


def run(cmd, cwd, ok=True, env=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
    if ok is True and r.returncode != 0:
        raise AssertionError(f"{cmd} failed:\n{r.stdout}\n{r.stderr}")
    if ok is False and r.returncode == 0:
        raise AssertionError(f"{cmd} should fail:\n{r.stdout}\n{r.stderr}")
    return r


def git(cwd, *args, ok=True):
    return run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", *args], cwd, ok)


class HubTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.hub = self.base / "hub"
        # the hub as committed: KB engine and the data folders' .gitignore yes; KB data, venv, machine files no
        skip = shutil.ignore_patterns(".git", "workspaces", "registry.json", "STATUS.md", "backups", "__pycache__", ".DS_Store",
                                      ".pytest_cache", ".venv", "index", "kb-mcp.config.yaml", ".mcp.json",
                                      "run_graph_benchmark.py", "aiw.team.json")

        def ignore(d, names):
            p = Path(d)
            if p.parent.name == "knowledge-base" and p.parent.parent.name == "kb" and p.name in {"projects", "graph", "_imports"}:
                return [n for n in names if n != ".gitignore"]
            return skip(d, names)
        shutil.copytree(ROOT, self.hub, ignore=ignore)
        git(self.hub, "init", "-q", "-b", "main")
        git(self.hub, "add", "-A")
        git(self.hub, "commit", "-q", "-m", "hub")

    def tearDown(self):
        self.tmp.cleanup()

    # ---------- helpers ----------

    def aiw(self, *args, ok=True, home=None, cwd=None):
        import os
        env = dict(os.environ)
        env.pop("AIW_HOME", None)
        if home:
            env["HOME"] = str(home)
        return run([sys.executable, str(self.hub / "bin" / "aiw.py"), *args], cwd or self.hub, ok, env=env)

    def new(self, slug="demo", *extra):
        self.aiw("new", slug, *VARS, *extra)
        return self.hub / "workspaces" / slug

    def commit_template(self, msg="template change"):
        git(self.hub, "add", "-A")
        git(self.hub, "commit", "-q", "-m", msg)

    def append(self, path: Path, text: str):
        path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")

    def reg(self):
        return json.loads((self.hub / "hub" / "registry.json").read_text())

    # ---------- new / registry ----------

    def test_new_matches_init_sh_output(self):
        child = self.new()
        other = self.base / "init-ws" / "demo"
        run(["bash", str(self.hub / "init.sh"), str(other), "--yes", *VARS], self.hub)
        skip = {".aiw", "PROJECT-STATUS-SUMMARY.md"}
        files = lambda r: {p.relative_to(r).as_posix() for p in r.rglob("*") if p.is_file() and not skip & set(p.relative_to(r).parts)}
        self.assertEqual(files(child), files(other))
        for rel in files(child):
            self.assertEqual((child / rel).read_bytes(), (other / rel).read_bytes(), rel)
        self.assertFalse((child / ".aiw-managed").exists())

    def test_new_writes_config_manifest_registry_and_keeps_hub_clean(self):
        child = self.new("demo", "--kb-project", "alpha", "--git", "--remote", "git@example.com:team/demo-ai.git")
        cfg = json.loads((child / ".aiw" / "config.json").read_text())
        self.assertEqual(cfg["vars"]["PREFIX"], "dm")
        self.assertEqual(cfg["kb_project"], "alpha")
        manifest = json.loads((child / ".aiw" / "manifest.json").read_text())
        self.assertIn("overlay/.ai/scripts/flow.py", manifest["files"])
        self.assertNotIn("overlay/.ai/TEAM.md", manifest["files"])  # seed data is not managed
        self.assertEqual(self.reg()["children"]["demo"]["kb_project"], "alpha")
        self.assertEqual(git(child, "remote", "get-url", "origin").stdout.strip(), "git@example.com:team/demo-ai.git")
        self.assertEqual(git(self.hub, "status", "--porcelain").stdout.strip(), "")  # registry + child ignored
        self.aiw("new", "demo", *VARS, ok=False)  # duplicate slug
        self.aiw("new", "Bad_Slug", *VARS, ok=False)

    # ---------- sync ----------

    def test_sync_updates_untouched_keeps_customized_never_touches_seed(self):
        child = self.new()
        self.append(self.hub / "template/scripts/doctor.sh", "\n# v2 doctor\n")
        self.append(self.hub / "template/overlay/.claude/skills/__PREFIX__-flow/SKILL.md", "\n<!-- v2 flow -->\n")
        self.append(self.hub / "template/overlay/.ai/TEAM.md", "\nv2 team line\n")
        self.commit_template()
        skill = child / "overlay/.claude/skills/dm-flow/SKILL.md"
        self.append(skill, "\nproject custom\n")
        team_before = (child / "overlay/.ai/TEAM.md").read_text()
        out = self.aiw("sync", "demo", "--dry-run").stdout
        self.assertIn("update   scripts/doctor.sh", out)
        self.assertIn("conflict overlay/.claude/skills/dm-flow/SKILL.md", out)
        self.assertNotIn("v2 doctor", (child / "scripts/doctor.sh").read_text())  # dry run
        self.aiw("sync", "demo")
        self.assertIn("v2 doctor", (child / "scripts/doctor.sh").read_text())
        self.assertIn("project custom", skill.read_text())
        self.assertNotIn("v2 flow", skill.read_text())
        self.assertIn("v2 flow", (skill.parent / "SKILL.md.aiw-new").read_text())
        self.assertEqual((child / "overlay/.ai/TEAM.md").read_text(), team_before)
        self.assertIn("project custom", (child / ".claude/skills/dm-flow/SKILL.md").read_text())  # root copy refreshed
        # resolve: merge both, delete .aiw-new, sync again records the new base
        skill.write_text((skill.parent / "SKILL.md.aiw-new").read_text() + "\nproject custom\n")
        (skill.parent / "SKILL.md.aiw-new").unlink()
        out = self.aiw("sync", "demo").stdout
        self.assertIn("resolved overlay/.claude/skills/dm-flow/SKILL.md", out)
        self.assertFalse((skill.parent / "SKILL.md.aiw-new").exists())
        self.assertEqual(json.loads((child / ".aiw/manifest.json").read_text())["pending"], {})
        self.assertNotIn("conflict", self.aiw("sync", "demo", "--dry-run").stdout)  # stable: nothing left to merge
        # next template change of a file the child kept at its base → plain update
        self.append(self.hub / "template/scripts/doctor.sh", "# v3 doctor\n")
        self.commit_template("v3")
        self.aiw("sync", "demo")
        self.assertIn("v3 doctor", (child / "scripts/doctor.sh").read_text())

    def test_sync_adds_new_deletes_removed_and_keeps_customized_orphans(self):
        child = self.new()
        (self.hub / "template/scripts/new-tool.sh").write_text("#!/bin/sh\necho new\n")
        (self.hub / "template/docs/07-troubleshooting.md").unlink()
        (self.hub / "template/docs/06-command-reference.md").unlink()
        self.commit_template()
        self.append(child / "docs/06-command-reference.md", "\nproject notes\n")
        out = self.aiw("sync", "demo").stdout
        self.assertIn("add      scripts/new-tool.sh", out)
        self.assertIn("delete   docs/07-troubleshooting.md", out)
        self.assertIn("orphan   docs/06-command-reference.md", out)
        self.assertTrue((child / "scripts/new-tool.sh").is_file())
        self.assertFalse((child / "docs/07-troubleshooting.md").exists())
        self.assertTrue((child / "docs/06-command-reference.md").exists())
        manifest = json.loads((child / ".aiw/manifest.json").read_text())
        self.assertNotIn("docs/06-command-reference.md", manifest["files"])

    def test_sync_brings_knowledge_tooling_never_knowledge_data(self):
        child = self.new()
        tooling = ["overlay/.ai/knowledge/README.md", "overlay/.ai/knowledge/vocabulary.yaml", "overlay/.ai/scripts/know.py",
                   "overlay/.ai/templates/knowledge/adr.md", "overlay/.ai/templates/knowledge/doc.md"]
        manifest_p = child / ".aiw/manifest.json"
        manifest = json.loads(manifest_p.read_text())
        for rel in tooling:                              # a child made before the knowledge layer existed
            (child / rel).unlink()
            manifest["files"].pop(rel, None)
        manifest_p.write_text(json.dumps(manifest))
        tpl = self.hub / "template/overlay/.ai/knowledge"
        self.append(tpl / "_meta.yaml", "# v2 meta\n")
        self.append(tpl / "domain.md", "\nv2 domain\n")
        self.append(tpl / "vocabulary.local.yaml", "# v2 local\n")
        self.commit_template()
        out = self.aiw("sync", "demo", "--dry-run").stdout
        for rel in tooling:
            self.assertIn(f"add      {rel}", out)
        for seed in ("_meta.yaml", "domain.md", "vocabulary.local.yaml", "architecture.md", "decisions/"):
            self.assertNotIn(seed, out)
        self.aiw("sync", "demo")
        for rel in tooling:
            self.assertTrue((child / rel).is_file(), rel)
        k = child / "overlay/.ai/knowledge"
        self.assertNotIn("v2", (k / "_meta.yaml").read_text() + (k / "domain.md").read_text())

    def test_child_gitignore_keeps_knowledge_index_and_raw_imports_out(self):
        child = self.new()
        git(child, "init", "-q", "-b", "main")
        ai = child / "overlay/.ai"
        for rel in ("index/knowledge.md", "knowledge/_imports/raw/spec.pdf", "knowledge/_imports/converted/spec.md"):
            (ai / rel).parent.mkdir(parents=True, exist_ok=True)
            (ai / rel).write_text("x\n")
        for rel in ("index/knowledge.md", "knowledge/_imports/raw/spec.pdf", "knowledge/_imports/converted/spec.md"):
            git(child, "check-ignore", "-q", f"overlay/.ai/{rel}")
        git(child, "check-ignore", "-q", "overlay/.ai/knowledge/_imports/_sources.md", ok=False)

    # ---------- migrate knowledge (AC-11, AC-12) ----------

    def old_layout_child(self):
        """A child as an older template made it: context/ + decisions/, already synced (know.py present)."""
        child = self.new()
        ai = child / "overlay/.ai"
        k = ai / "knowledge"
        for rel in ("demo-app", "decisions", "_imports"):
            shutil.rmtree(k / rel)
        for rel in ("domain.md", "_meta.yaml", "vocabulary.local.yaml"):
            (k / rel).unlink()
        files = {
            "context/03-project/architecture.md": "---\ntitle: Demo architecture\ntags: [architecture, deploy]\n"
                "updated: 2026-05-01\nstatus: active\n---\n**TL;DR:** Next.js on Cloud Run, API on GAE.\n\n# Architecture\n",
            "context/03-project/codebase-map.md": "---\ntitle: Codebase map\ntags: [code]\nupdated: 2026-05-01\nstatus: draft\n---\n"
                "**TL;DR:** Map of folder → purpose for `<repo>`.\n\n# Map\nsee context/03-project/domain.md\n",
            "context/02-team/tech-stack.md": "---\ntitle: Tech stack\ntags: [tech]\nupdated: 2026-05-01\nstatus: active\n---\n"
                "**TL;DR:** Node 22, Next.js 15, PostgreSQL 16.\n",
            "context/03-project/domain.md": "---\ntitle: Business domain\ntags: [domain]\nupdated: 2026-05-01\nstatus: active\n---\n"
                "**TL;DR:** Members book courts; one booking per member per day.\n",
            "decisions/adr-0000-template.md": "---\ntitle: ADR-XXXX [Title]\n---\n# template\n",
            "decisions/adr-0001-hosting.md": "---\ntitle: ADR-0001 — Hosting: Cloud Run\ntags: [adr]\nupdated: 2026-04-02\n"
                "status: active\n---\n**TL;DR:** Cloud Run because it scales to zero.\n\n# ADR-0001\n\n- **Date:** 2026-04-01 · "
                "**Status:** Accepted · **Decided by:** An\n",
            "INDEX.md": "# INDEX\n\n## Context\n| `.ai/context/03-project/architecture.md` | Components | Build |\n"
                "| `.ai/context/03-project/project-brief.md` | Brief | Planning |\nour custom row stays\n\n## Decisions\n"
                "| `.ai/decisions/adr-0000-template.md` | ADR template | Writing |\n| `.ai/decisions/adr-0001-hosting.md` | Hosting | Deploy |\n"
                "\n## Working tools\n| x | y | z |\n",
            "tasks/phase1/progress.md": "# progress\nsee .ai/context/03-project/architecture.md\n",
        }
        for rel, text in files.items():
            (ai / rel).parent.mkdir(parents=True, exist_ok=True)
            (ai / rel).write_text(text, encoding="utf-8")
        agents = child / "overlay/AGENTS.md"
        agents.write_text("# Project\nFor coding: `.ai/context/03-project/codebase-map.md` first.\n", encoding="utf-8")
        git(child, "init", "-q", "-b", "main")
        git(child, "add", "-A")
        git(child, "commit", "-q", "-m", "old layout")
        return child

    def test_migrate_refuses_uncommitted_changes(self):
        child = self.old_layout_child()
        self.append(child / "overlay/.ai/INDEX.md", "\nwork in progress\n")
        r = self.aiw("demo", "migrate", "knowledge", ok=False)
        self.assertIn("uncommitted changes in overlay/.ai", r.stderr)
        self.assertTrue((child / "overlay/.ai/context/03-project/architecture.md").is_file())
        self.assertFalse((child / "overlay/.ai/knowledge/_meta.yaml").exists())

    def test_migrate_moves_rewrites_and_is_idempotent(self):
        child = self.old_layout_child()
        ai = child / "overlay/.ai"
        before = {p: p.read_bytes() for p in ai.rglob("*") if p.is_file()}
        out = self.aiw("demo", "migrate", "knowledge", "--dry-run").stdout
        self.assertIn("move     overlay/.ai/context/03-project/architecture.md → overlay/.ai/knowledge/demo-app/architecture.md", out)
        self.assertEqual(before, {p: p.read_bytes() for p in ai.rglob("*") if p.is_file()})     # dry run
        out = self.aiw("demo", "migrate", "knowledge").stdout
        self.assertIn("check type + affects", out)
        k = ai / "knowledge"
        import importlib.util
        spec = importlib.util.spec_from_file_location("know_t", ai / "scripts/know.py")
        know = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(know)

        def fm(p):
            return know.parse_yaml(*know.split_frontmatter(p.read_text(encoding="utf-8")))
        arch = fm(k / "demo-app/architecture.md")
        self.assertEqual((arch["title"], arch["component"], arch["scope"], arch["summary"], arch["updated"], arch["tags"]),
                         ("Demo architecture", "demo-app", "architecture", "Next.js on Cloud Run, API on GAE.", "2026-05-01",
                          ["architecture", "deploy"]))
        self.assertEqual(arch["verification"], {"status": "unverified"})
        self.assertNotIn("status", arch)
        self.assertEqual(fm(k / "demo-app/codebase-map.md")["summary"], "TODO")              # placeholder TL;DR
        self.assertEqual(fm(k / "domain.md")["component"], "project")
        self.assertEqual(fm(k / "demo-app/tech-stack.md")["scope"], "tech-stack")
        adr = fm(k / "decisions/adr-0001-hosting.md")
        self.assertEqual((adr["title"], adr["date"], adr["status"], adr["summary"], adr["affects"]),
                         ("ADR-0001 — Hosting: Cloud Run", "2026-04-01", "accepted", "Cloud Run because it scales to zero.", []))
        self.assertFalse((ai / "decisions").exists())
        self.assertFalse((ai / "context/03-project/architecture.md").exists())
        self.assertTrue((k / "_meta.yaml").is_file() and (k / "_imports/_sources.md").is_file())
        self.assertIn("demo-app:", (k / "_meta.yaml").read_text())
        index = (ai / "INDEX.md").read_text()
        self.assertIn("| `.ai/knowledge/demo-app/architecture.md` | Components | Build |", index)
        self.assertIn("| `.ai/knowledge/decisions/adr-0001-hosting.md` | Hosting | Deploy |", index)
        self.assertIn("our custom row stays", index)
        self.assertIn("`.ai/context/03-project/project-brief.md`", index)
        self.assertNotIn("adr-0000-template", index)
        self.assertLess(index.index("## Knowledge"), index.index("## Working tools"))
        self.assertIn("see knowledge/domain.md", (k / "demo-app/codebase-map.md").read_text())
        self.assertIn("`.ai/knowledge/demo-app/codebase-map.md`", (child / "overlay/AGENTS.md").read_text())
        self.assertIn(".ai/context/03-project/architecture.md", (ai / "tasks/phase1/progress.md").read_text())  # never touched
        self.assertIn("summary not filled", out)                                             # know.py check ran
        self.assertIn("1 error(s)", out)
        git(child, "add", "-A")
        git(child, "commit", "-q", "-m", "migrated")
        after = {p: p.read_bytes() for p in ai.rglob("*") if p.is_file()}
        self.assertIn("nothing to migrate", self.aiw("demo", "migrate", "knowledge").stdout)
        self.assertEqual(after, {p: p.read_bytes() for p in ai.rglob("*") if p.is_file()})

    def test_migrate_needs_synced_tooling(self):
        child = self.old_layout_child()
        (child / "overlay/.ai/scripts/know.py").unlink()
        git(child, "commit", "-qam", "no know")
        self.assertIn("run 'aiw demo sync' first", self.aiw("demo", "migrate", "knowledge", ok=False).stderr)

    def test_status_shows_knowledge(self):
        self.new()
        out = self.aiw("status").stdout
        self.assertIn("| Knowledge |", out)
        self.assertIn("4 docs (0 verified) · 2 ADR", out)
        self.assertIn("knowledge: 4 docs (0 verified) · 2 ADR", self.aiw("demo", "status").stdout)
        data = json.loads(self.aiw("demo", "status", "--json").stdout)
        self.assertEqual(data["knowledge"]["docs"], 4)
        shutil.rmtree(self.hub / "workspaces/demo/overlay/.ai/knowledge")
        self.assertIn("— (aiw demo migrate knowledge)", self.aiw("status").stdout)

    def test_adopt_writes_only_aiw_and_never_overwrites(self):
        ws = self.base / "elsewhere" / "old-ws"
        run(["bash", str(self.hub / "init.sh"), str(ws), "--yes", *VARS], self.hub)
        self.append(ws / "scripts/share.sh", "\n# project tweak\n")
        before = {p.relative_to(ws).as_posix(): p.read_bytes() for p in ws.rglob("*") if p.is_file()}
        out = self.aiw("adopt", str(ws), "--slug", "old", *VARS).stdout
        self.assertIn("1 customized", out)
        after = {p.relative_to(ws).as_posix(): p.read_bytes() for p in ws.rglob("*") if p.is_file() and ".aiw" not in p.parts}
        self.assertEqual(before, after)
        self.append(self.hub / "template/scripts/share.sh", "\n# v2 share\n")
        self.commit_template()
        self.aiw("sync", "old")
        self.assertIn("project tweak", (ws / "scripts/share.sh").read_text())
        self.assertIn("v2 share", (ws / "scripts/share.sh.aiw-new").read_text())

    # ---------- clone / status ----------

    def test_clone_registers_child_from_its_config(self):
        child = self.new("demo", "--git")
        git(child, "add", "-A")
        git(child, "commit", "-q", "-m", "init")
        self.aiw("clone", str(child), "--slug", "demo2", "--path", str(self.base / "clone"))
        self.assertIn("demo2", self.reg()["children"])
        self.assertTrue((self.base / "clone" / ".claude/skills/dm-status/SKILL.md").is_file())
        plain = self.base / "plain"
        plain.mkdir()
        git(plain, "init", "-q")
        git(plain, "commit", "-q", "--allow-empty", "-m", "x")
        r = self.aiw("clone", str(plain), "--path", str(self.base / "plain-clone"), ok=False)
        self.assertIn("not a hub child", r.stderr)

    def test_status_reports_features_tasks_and_template_drift(self):
        child = self.new()
        flow = child / "overlay/.ai/scripts/flow.py"
        run([sys.executable, str(flow), "new", "Export CSV", "--owner", "Chi", "--size", "lite"], child)
        data = json.loads(self.aiw("status", "--json").stdout)
        s = data["children"][0]
        self.assertEqual((s["slug"], s["features_open"], s["tasks_total"]), ("demo", 1, 3))
        self.assertEqual(s["features_by_stage"], {"define": 1})
        self.assertTrue(s["template_current"])
        self.append(self.hub / "template/scripts/doctor.sh", "\n# v2\n")
        self.commit_template()
        s = json.loads(self.aiw("status", "--json").stdout)["children"][0]
        self.assertFalse(s["template_current"])
        text = self.aiw("status").stdout
        self.assertIn("⚠ behind", text)
        self.assertTrue((self.hub / "hub/STATUS.md").is_file())

    # ---------- KB ----------

    def kbd(self) -> Path:
        return self.hub / "kb" / "knowledge-base"

    # Fake local KB data. Names are built at run time so this tracked file never contains them
    # (otherwise `aiw kb leaks` would rightly flag this very test file).
    P1, P2, ORG = "zo" + "rgproj", "qu" + "uxproj", "Zo" + "rgCorp"
    C1 = P1 + "-portal"

    def make_kb(self):
        """Fake local KB data inside the hub KB (gitignored)."""
        kb = self.kbd()
        P1, P2, C1, ORG = self.P1, self.P2, self.C1, self.ORG
        for rel, text in {
            f"projects/{P1}/_meta.yaml": f"project: {P1}\nrepos:\n  {C1}:\n    repo_url: https://github.com/{ORG}/{C1}\n",
            f"projects/{P1}/{C1}/architecture.md": f"# {C1}\nverification: verified\n",
            f"projects/{P1}/_imports/raw.md": "raw import\n",
            f"projects/{P1}/{C1}/diagram.png": "binary",
            f"projects/{P2}/_meta.yaml": f"project: {P2} — other client\n",
        }.items():
            p = kb / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        return kb

    def test_kb_export_copies_only_the_childs_project(self):
        kb = self.make_kb()
        child = self.new("demo", "--kb-project", self.P1)
        self.aiw("kb", "export", "demo")
        dest = child / "overlay/.ai/context/kb"
        exported = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
        self.assertEqual(exported, [".export.json", "README.md", "_meta.yaml", f"{self.C1}/architecture.md"])
        self.assertNotIn(self.P2, "".join(p.read_text() for p in dest.rglob("*") if p.is_file()))
        (kb / f"projects/{self.P1}/{self.C1}/architecture.md").unlink()
        self.aiw("kb", "export", "demo")
        self.assertFalse((dest / f"{self.C1}/architecture.md").exists())  # removed upstream → removed in the mirror
        (kb / f"projects/{self.P1}/notes.md").write_text("token ghp_" + "a" * 36 + "\n")
        r = self.aiw("kb", "export", "demo", ok=False)
        self.assertIn("secret pattern", r.stderr)
        self.assertFalse((dest / "notes.md").exists())
        self.assertEqual(git(self.hub, "status", "--porcelain").stdout.strip(), "")  # KB data never tracked

    def test_install_writes_kb_pointer_once_and_excludes_it(self):
        kb = self.make_kb().resolve()
        self.new("demo", "--kb-project", self.P1)
        repo = self.base / "demo-app"
        repo.mkdir()
        git(repo, "init", "-q")
        (repo / ".git/info/exclude").write_text(".ai\nCLAUDE.md\nAGENTS.md\n.claude\n")
        self.aiw("install", "demo", str(repo))
        pointer = (repo / "CLAUDE.local.md").read_text()
        self.assertIn(f"`{self.P1}`", pointer)
        self.assertIn(f"KB: {kb}", pointer)
        self.assertNotIn("<hub>", pointer)
        self.assertIn("CLAUDE.local.md", (repo / ".git/info/exclude").read_text())
        (repo / "CLAUDE.local.md").write_text("mine\n")
        out = self.aiw("install", "demo", str(repo)).stdout
        self.assertIn("left unchanged", out)
        self.assertEqual((repo / "CLAUDE.local.md").read_text(), "mine\n")
        self.assertTrue((repo / ".ai").is_symlink())

    def test_kb_candidates_lists_adrs_retro_lessons_and_facts(self):
        child = self.new("demo", "--kb-project", self.P1)
        ai = child / "overlay/.ai"
        (ai / "knowledge/decisions/adr-0003-cache.md").write_text("# ADR-0003 Cache API responses\n")
        retro = ai / "features/F001-x/RETRO.md"
        retro.parent.mkdir(parents=True)
        retro.write_text("# RETRO\n## 4. Knowledge updates\n- [system] Cloud Run needs min instances 1 → facts\n- [process] standup\n")
        self.append(ai / "memory/facts.md", "\n- [2099-01-01] [deploy] Purge CDN after deploy → step 4\n")
        out = self.aiw("kb", "candidates", "demo", "--since", "2000-01-01").stdout
        self.assertIn("[ADR]    overlay/.ai/knowledge/decisions/adr-0003-cache.md — ADR-0003 Cache API responses", out)
        self.assertIn("[system] Cloud Run needs min instances 1", out)
        self.assertNotIn("[process]", out)
        self.assertIn("Purge CDN after deploy", out)

    def test_kb_init_creates_local_data_and_config(self):
        out = self.aiw("kb", "init").stdout
        kb = self.kbd()
        for d in ["projects", "graph/code", "_imports/raw"]:
            self.assertTrue((kb / d).is_dir(), d)
        cfg = (kb / "kb-mcp/kb-mcp.config.yaml").read_text()
        self.assertIn(f"kb_root: {kb.resolve()}", cfg)
        self.assertNotIn("acme", cfg)                       # example repos are not copied
        self.assertIn("claude mcp add", out)
        self.assertEqual(git(self.hub, "status", "--porcelain").stdout.strip(), "")  # all of it ignored

    def test_kb_import_copies_project_data_never_engine(self):
        old = self.base / "old-kb" / "knowledge-base"
        p = self.P1
        files = {f"projects/{p}/_meta.yaml": f"project: {p}\n", f"graph/code/{p}--web.json": "{}",
                 f"_imports/raw/{p}/spec.md": "spec\n", "scripts/build_index.py": "print('OLD ENGINE')\n",
                 "kb-mcp/kb-mcp.config.yaml": f"kb_root: {old}\nrepos:\n  {p}/web: ~/x\n"}
        for rel, text in files.items():
            (old / rel).parent.mkdir(parents=True, exist_ok=True)
            (old / rel).write_text(text)
        engine_before = (self.kbd() / "scripts/build_index.py").read_text()
        out = self.aiw("kb", "import", str(old.parent)).stdout
        self.assertIn("imported 3 data file(s)", out)
        self.assertTrue((self.kbd() / f"graph/code/{p}--web.json").is_file())
        self.assertEqual((self.kbd() / "scripts/build_index.py").read_text(), engine_before)
        self.assertIn(f"kb_root: {self.kbd().resolve()}", (self.kbd() / "kb-mcp/kb-mcp.config.yaml").read_text())
        self.assertEqual(git(self.hub, "status", "--porcelain").stdout.strip(), "")

    def test_kb_leaks_flags_project_names_and_personal_paths(self):
        self.make_kb()
        self.assertIn("no leaks", self.aiw("kb", "leaks").stdout)
        notes = self.hub / "notes.md"
        notes.write_text(f"see the {self.C1} checkout\n")
        self.assertIn(f"LEAK notes.md: '{self.C1}'", self.aiw("kb", "leaks", ok=False).stdout)
        notes.write_text(f"owned by {self.ORG}\n")
        self.assertIn(f"'{self.ORG}'", self.aiw("kb", "leaks", ok=False).stdout)
        notes.write_text("cd /Users/" + "jane/projects\n")
        self.assertIn("personal path", self.aiw("kb", "leaks", ok=False).stdout)
        self.assertIn("FAIL", self.aiw("doctor", ok=False).stdout)
        notes.write_text("generic text with /Users/<user>/ placeholders\n")
        self.assertIn("no leaks", self.aiw("kb", "leaks").stdout)

    def test_kb_tools_run_from_the_hub_and_repath(self):
        self.make_kb()
        (self.kbd() / "scripts/build_index.py").write_text("import sys; print('index built', ' '.join(sys.argv[1:]))\n")
        self.assertIn("index built --check", self.aiw("kb", "build", "--check").stdout)
        self.assertIn("kb-mcp/server.py", self.aiw("kb", "mcp").stdout)
        self.aiw("kb", "init")
        cfg = self.kbd() / "kb-mcp/kb-mcp.config.yaml"
        cfg.write_text(cfg.read_text().replace(str(self.hub.resolve()), "/old/hub/place"))
        self.assertIn("FAIL KB MCP config", self.aiw("doctor", ok=False).stdout)
        self.aiw("kb", "repath", "--from", "/old/hub/place/kb")
        self.assertIn(f"kb_root: {self.hub.resolve()}/kb/knowledge-base", cfg.read_text())

    # ---------- tool repo vs team instance ----------

    def bare(self, name):
        path = self.base / f"{name}.git"
        run(["git", "init", "-q", "--bare", "-b", "main", str(path)], self.base)
        return path

    def test_tool_repo_never_shares_kb_data(self):
        self.make_kb()
        self.assertIn("team repo only", self.aiw("kb", "share", ok=False).stderr)
        self.assertIn("tool repo itself", self.aiw("upgrade", ok=False).stderr)
        self.assertEqual(git(self.hub, "status", "--porcelain").stdout.strip(), "")
        self.assertIn("tool repo: KB project data is gitignored", self.aiw("doctor").stdout)

    def test_team_init_shares_kb_data_in_the_team_repo(self):
        tool, team = self.bare("tool"), self.bare("team")
        git(self.hub, "remote", "add", "origin", str(tool))
        out = self.aiw("team", "init", "--name", "GNT", "--remote", str(team)).stdout
        self.assertIn("team instance 'GNT'", out)
        self.assertEqual(git(self.hub, "remote", "get-url", "upstream").stdout.strip(), str(tool))
        self.assertEqual(git(self.hub, "remote", "get-url", "origin").stdout.strip(), str(team))
        self.assertFalse((self.kbd() / "projects/.gitignore").exists())
        self.aiw("team", "init", "--name", "GNT", ok=False)  # once only
        git(self.hub, "add", "-A")
        git(self.hub, "commit", "-q", "-m", "team: init")
        self.make_kb()
        status = git(self.hub, "status", "--porcelain").stdout
        self.assertIn("kb/knowledge-base/projects/", status)          # data is now shareable
        self.assertNotIn("kb/knowledge-base/index", status)
        self.assertIn("no leaks", self.aiw("kb", "leaks").stdout)     # team data is not a leak in its own repo
        doctor = self.aiw("doctor").stdout
        self.assertIn("team instance 'GNT': KB data shared", doctor)
        self.assertIn("upstream remote set", doctor)
        dry = self.aiw("kb", "share", "--dry-run").stdout
        self.assertIn("changed file(s)", dry)
        self.assertEqual(git(self.hub, "diff", "--cached", "--name-only").stdout.strip(), "")
        self.aiw("kb", "share")
        log = run(["git", "--git-dir", str(team), "log", "--oneline", "main"], self.base).stdout
        self.assertIn("team: share data", log)
        tree = run(["git", "--git-dir", str(team), "ls-tree", "-r", "--name-only", "main"], self.base).stdout
        self.assertIn(f"kb/knowledge-base/projects/{self.P1}/_meta.yaml", tree)
        self.assertNotIn("registry.json", tree)
        self.assertIn("nothing new to share", self.aiw("kb", "share").stdout)
        self.assertIn("git fetch upstream && git merge upstream/main", self.aiw("upgrade").stdout)

    # ---------- the one-aiw command surface ----------

    def test_init_makes_this_clone_the_team_repo_then_sets_up_machines(self):
        r = self.aiw("init", ok=False)
        self.assertIn("aiw init --name", r.stderr)
        tool, team = self.bare("tool"), self.bare("team")
        git(self.hub, "remote", "add", "origin", str(tool))
        out = self.aiw("init", "--name", "GNT", "--remote", str(team)).stdout
        self.assertIn("team instance 'GNT'", out)
        self.assertIn("ready", out)                                   # machine set up in the same run
        self.assertTrue((self.kbd() / "projects").is_dir())
        self.assertEqual(git(self.hub, "remote", "get-url", "origin").stdout.strip(), str(team))
        self.assertIn("setting up this machine", self.aiw("init").stdout)
        self.assertIn("already team", self.aiw("init", "--name", "Other", ok=False).stderr)

    def test_add_creates_new_for_an_empty_remote_and_clones_an_existing_one(self):
        remote = self.bare("shop-ai")
        out = self.aiw("add", "--name", "shop", "--remote", str(remote)).stdout
        self.assertIn("created", out)
        child = self.hub / "workspaces" / "shop"
        self.assertEqual(git(child, "remote", "get-url", "origin").stdout.strip(), str(remote))
        cfg = json.loads((child / ".aiw/config.json").read_text())
        self.assertEqual((cfg["vars"]["PROJECT"], cfg["vars"]["CODE_REPO"], cfg["vars"]["PREFIX"]), ("shop", "shop", "pj"))
        git(child, "add", "-A")
        git(child, "commit", "-q", "-m", "init")
        git(child, "push", "-q", "origin", "main")
        out = self.aiw("add", "--name", "shop-copy", "--remote", str(remote)).stdout
        self.assertIn("cloned", out)
        self.assertTrue((self.hub / "workspaces/shop-copy/.aiw/config.json").is_file())
        self.assertIn("shop-copy", self.aiw("list").stdout)
        self.assertIn("cannot reach", self.aiw("add", "--name", "x1", "--remote", str(self.base / "nope.git"), ok=False).stderr)
        self.assertIn("not one of aiw's commands", self.aiw("add", "--name", "status", ok=False).stderr)

    def test_add_with_path_registers_an_existing_workspace(self):
        ws = self.base / "elsewhere" / "old-ws"
        run(["bash", str(self.hub / "init.sh"), str(ws), "--yes", *VARS], self.hub)
        out = self.aiw("add", "--name", "old", "--path", str(ws), "--project", "Demo", "--code-repo", "demo-app",
                       "--prefix", "dm", "--track", "phase1").stdout
        self.assertIn("adopted", out)
        self.assertEqual(self.reg()["children"]["old"]["path"], str(ws.resolve()))

    def test_project_commands_work_on_that_project_only(self):
        self.aiw("add", "--name", "shop")
        self.aiw("add", "--name", "blog")
        self.assertIn("created", self.aiw("shop", "flow", "new", "Export CSV", "--owner", "Chi", "--size", "lite").stdout)
        status = self.aiw("shop", "status").stdout
        self.assertIn("# shop", status)
        self.assertIn("template: current", status)
        self.assertIn("Export CSV", status)                          # its feature board
        self.assertNotIn("Export CSV", self.aiw("blog", "status").stdout)
        self.assertEqual(json.loads(self.aiw("shop", "status", "--json").stdout)["features_open"], 1)
        self.assertIn("Export CSV", self.aiw("shop", "flow").stdout)  # default: board
        self.assertEqual(self.aiw("shop", "path").stdout.strip(), str(self.hub.resolve() / "workspaces/shop"))
        self.assertIn("same", self.aiw("shop", "sync", "--dry-run").stdout)
        r = self.aiw("nosuch", "status", ok=False)
        self.assertIn("neither an aiw command nor a project", r.stderr)

    def test_aiw_finds_its_folder_from_any_subfolder(self):
        self.aiw("add", "--name", "shop")
        deep = self.hub / "workspaces/shop/overlay/.ai/tasks"
        self.assertIn("shop", self.aiw("list", cwd=deep).stdout)
        self.assertIn("# shop", self.aiw("shop", "status", cwd=deep).stdout)

    def test_knowledge_commands_are_top_level(self):
        self.make_kb()
        (self.kbd() / "scripts/build_index.py").write_text("import sys; print('index built', ' '.join(sys.argv[1:]))\n")
        self.assertIn("index built --check", self.aiw("build", "--check").stdout)
        self.assertIn("no leaks", self.aiw("leaks").stdout)
        self.assertIn("kb-mcp/server.py", self.aiw("mcp").stdout)
        self.assertIn("team repo only", self.aiw("share", ok=False).stderr)
        self.assertIn("aiw init --name", self.aiw("help").stdout)

    # ---------- same commands on macOS / Linux / Windows ----------

    def test_launchers_for_every_shell(self):
        out = run(["sh", str(self.hub / "bin/aiw"), "help"], self.hub).stdout
        self.assertIn("aiw init --name", out)
        cmd = (self.hub / "bin/aiw.cmd").read_bytes()
        self.assertIn(b"\r\n", cmd)                                 # cmd.exe needs CRLF
        self.assertIn(b'"%~dp0aiw.py" %*', cmd)
        self.assertIn(b"py -3", cmd)
        attrs = (self.hub / ".gitattributes").read_text()
        for rule in ("bin/aiw text eol=lf", "*.sh text eol=lf", "*.cmd text eol=crlf"):
            self.assertIn(rule, attrs)

    def test_cli_link_works_from_anywhere(self):
        bindir = self.base / "localbin"
        out = self.aiw("cli", "--dir", str(bindir)).stdout
        self.assertIn("linked", out)
        self.assertTrue((bindir / "aiw").is_symlink())
        self.assertIn("already points", self.aiw("cli", "--dir", str(bindir)).stdout)
        self.aiw("add", "--name", "shop")
        deep = self.hub / "workspaces/shop/overlay"
        self.assertIn("shop", run(["sh", str(bindir / "aiw"), "list"], deep).stdout)   # symlinked launcher, any sub-folder

    def test_skills_reach_other_ai_tools_only_when_git_ignores_them(self):
        child = self.new("demo")
        repo = self.base / "demo-app"
        repo.mkdir()
        git(repo, "init", "-q")
        exclude = repo / ".git/info/exclude"
        exclude.write_text(".ai\nCLAUDE.md\nAGENTS.md\n.claude\n")
        sync = str(child / "scripts/sync.sh")
        out = run(["bash", str(child / "install.sh"), str(repo), "--no-hooks"], child).stdout
        self.assertIn("skipped .agents/skills", out)
        self.assertFalse((repo / ".agents").exists())          # never shows up in the code repo's git status
        run(["bash", sync, "--check", str(repo)], child)       # and is not reported as drift
        with open(exclude, "a") as fh:
            fh.write(".agents\n")
        run(["bash", sync, str(repo)], child)
        a, c = repo / ".agents/skills", repo / ".claude/skills"
        rel = lambda d: {p.relative_to(d).as_posix(): p.read_bytes() for p in d.rglob("*") if p.is_file()}
        self.assertEqual(rel(a), rel(c))
        self.assertIn("dm-build/debugging.md", rel(a))
        self.assertEqual(run(["git", "status", "--porcelain"], repo).stdout, "")
        # edited in the other tool's copy → collected; edited differently in both → left for a person
        src = child / "overlay/.claude/skills"
        self.append(a / "dm-flow/SKILL.md", "\nfrom another tool\n")
        self.assertIn(".agents/skills/dm-flow/SKILL.md", run(["bash", sync, "--check", str(repo)], child, ok=False).stdout)
        run(["bash", sync, "collect", str(repo)], child)
        self.assertIn("from another tool", (src / "dm-flow/SKILL.md").read_text())
        self.append(a / "dm-req/SKILL.md", "\none\n")
        self.append(c / "dm-req/SKILL.md", "\ntwo\n")
        before = (src / "dm-req/SKILL.md").read_text()
        self.assertIn("NOT collected skills/dm-req/SKILL.md", run(["bash", sync, "collect", str(repo)], child).stdout)
        self.assertEqual((src / "dm-req/SKILL.md").read_text(), before)
        # a skill the workspace dropped disappears from both places
        shutil.rmtree(src / "dm-report")
        run(["bash", sync, str(repo)], child)
        self.assertFalse((a / "dm-report").exists() or (c / "dm-report").exists())

    def test_workspace_root_serves_every_ai_tool(self):
        child = self.new("demo")
        for d in (".claude", ".agents"):
            self.assertTrue((child / d / "skills/dm-status/SKILL.md").is_file(), d)
        self.assertIn("@AGENTS.md", (child / "CLAUDE.md").read_text())
        self.assertIn("dm-flow", (child / "AGENTS.md").read_text())
        self.append(self.hub / "template/AGENTS.md", "\nv2 root line\n")
        self.append(self.hub / "template/overlay/AGENTS.md", "\nv2 repo line\n")
        self.commit_template()
        self.aiw("sync", "demo")
        self.assertIn("v2 root line", (child / "AGENTS.md").read_text())                 # managed
        self.assertNotIn("v2 repo line", (child / "overlay/AGENTS.md").read_text())      # project data

    def test_install_without_symlink_rights_uses_hard_links(self):
        import os
        self.new("demo")
        repo = self.base / "demo-app"
        repo.mkdir()
        git(repo, "init", "-q")
        (repo / ".git/info/exclude").write_text(".ai\nCLAUDE.md\nAGENTS.md\n.claude\n")
        child = self.hub / "workspaces/demo"
        env = dict(os.environ, AIW_LINK_MODE="hard")
        out = run(["bash", str(child / "install.sh"), str(repo), "--no-hooks"], child, env=env).stdout
        self.assertIn("hard link", out)
        claude = repo / "CLAUDE.md"
        self.assertFalse(claude.is_symlink())
        self.assertTrue(os.path.samefile(claude, child / "overlay/CLAUDE.md"))
        self.assertTrue((repo / ".ai").exists())
        again = run(["bash", str(child / "install.sh"), str(repo), "--no-hooks"], child, env=env).stdout
        self.assertIn("CLAUDE.md (already linked)", again)
        self.assertNotIn("backup", again)
        doctor = run(["bash", str(child / "scripts/doctor.sh"), str(repo)], child, ok=None).stdout
        self.assertIn("OK   CLAUDE.md linked", doctor)
        self.assertIn("OK   AGENTS.md linked", doctor)
        with open(child / "overlay/AGENTS.md", "a") as fh:      # one file: edits show on both sides
            fh.write("\nshared line\n")
        self.assertIn("shared line", (repo / "AGENTS.md").read_text())

    def test_leaks_flags_windows_personal_paths(self):
        notes = self.hub / "notes.md"
        notes.write_text("C:\\" + "Users\\jane\\projects\\x\n")
        self.assertIn("personal path", self.aiw("leaks", ok=False).stdout)
        notes.write_text("C:/" + "Users/jane/projects\n")
        self.assertIn("personal path", self.aiw("leaks", ok=False).stdout)
        notes.write_text("C:\\Users\\Public\\x and C:/Users/<user>/x\n")
        self.assertIn("no leaks", self.aiw("leaks").stdout)

    # ---------- team files: projects.json, TEAM.md, reports/ ----------

    def make_team(self):
        tool, team = self.bare("tool"), self.bare("team")
        git(self.hub, "remote", "add", "origin", str(tool))
        self.aiw("init", "--name", "GNT", "--remote", str(team))
        return team

    def test_template_keeps_no_team_files(self):
        self.aiw("add", "--name", "shop")
        self.assertFalse((self.hub / "projects.json").exists())
        self.assertIn("team repo only", self.aiw("status", "--save", ok=False).stderr)
        self.assertIn("team repo", self.aiw("add", "--all", ok=False).stderr)
        (self.hub / "projects.json").write_text("{}")
        self.assertIn("template holds team files", self.aiw("doctor", ok=False).stdout)

    def test_team_repo_records_projects_and_teammates_add_all(self):
        team = self.make_team()
        self.assertIn("# GNT — team", (self.hub / "TEAM.md").read_text())
        shop_remote = self.bare("shop-ai")
        self.aiw("add", "--name", "shop", "--remote", str(shop_remote), "--project", "Shop web")
        self.aiw("add", "--name", "draft")                                    # no remote yet
        projects = json.loads((self.hub / "projects.json").read_text())["projects"]
        self.assertEqual(projects["shop"]["remote"], str(shop_remote))
        self.assertEqual(projects["shop"]["project"], "Shop web")
        self.assertEqual(projects["draft"]["remote"], "")
        self.assertNotIn(str(self.hub), json.dumps(projects))                 # no machine paths
        child = self.hub / "workspaces/shop"
        git(child, "add", "-A"); git(child, "commit", "-q", "-m", "init"); git(child, "push", "-q", "origin", "main")
        git(self.hub, "add", "-A"); git(self.hub, "commit", "-q", "-m", "team: init")
        git(self.hub, "push", "-q", "-u", "origin", "main")                  # the lead pushes the team repo once
        self.assertIn("nothing new to share", self.aiw("share").stdout)
        tree = run(["git", "--git-dir", str(team), "ls-tree", "-r", "--name-only", "main"], self.base).stdout
        self.assertIn("projects.json", tree)
        self.assertIn("TEAM.md", tree)
        self.assertNotIn("workspaces/", tree)
        # a teammate: clone the team repo, aiw init, aiw add --all
        mate = self.base / "mate"
        git(self.base, "clone", "-q", str(team), str(mate))
        mate_aiw = lambda *a, ok=True: run([sys.executable, str(mate / "bin/aiw.py"), *a], mate, ok)
        self.assertIn("setting up this machine", mate_aiw("init").stdout)
        self.assertIn("not on this machine", mate_aiw("list").stdout)
        out = mate_aiw("add", "--all").stdout
        self.assertIn("cloned", out)
        self.assertIn("skip draft: no remote", out)
        self.assertTrue((mate / "workspaces/shop/.aiw/config.json").is_file())
        again = mate_aiw("add", "--all").stdout
        self.assertNotIn("cloned", again)                                     # shop is not cloned twice
        self.assertIn("skip draft", again)
        # owner gives draft a remote later → recorded for the team
        draft_remote = self.bare("draft-ai")
        self.aiw("draft", "remote", str(draft_remote))
        self.assertEqual(json.loads((self.hub / "projects.json").read_text())["projects"]["draft"]["remote"], str(draft_remote))
        self.assertIn("team projects: 2 in projects.json", self.aiw("doctor").stdout)

    def test_status_save_writes_weekly_team_report(self):
        self.make_team()
        self.aiw("add", "--name", "shop")
        out = self.aiw("status", "--save").stdout
        self.assertIn("saved reports/status-", out)
        reports = list((self.hub / "reports").glob("status-*-W*.md"))
        self.assertEqual(len(reports), 1)
        text = reports[0].read_text()
        self.assertIn("# GNT — status", text)
        self.assertIn("| shop |", text)
        self.assertNotIn(str(self.hub), text)
        self.aiw("status", "--save")
        self.assertEqual(len(list((self.hub / "reports").glob("status-*.md"))), 1)   # one file per week
        self.assertIn("no leaks", self.aiw("leaks").stdout)                            # team files are not leaks

    def test_doctor(self):
        self.new()
        out = self.aiw("doctor").stdout
        self.assertIn("result: 0 fail", out)
        self.assertIn("gitignored", out)


if __name__ == "__main__":
    unittest.main()

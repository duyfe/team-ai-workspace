#!/usr/bin/env python3
"""Build the KB index from frontmatter.

Scans projects/**/_meta.yaml and projects/**/*.md, validates all frontmatter
against shared/vocabulary.yaml, then generates:
  - index/projects.yaml           (full nested index — never edit by hand)
  - index/decisions.md            (decision log: one row per ADR — status/title/summary)
  - index/verification-report.md  (verification status dashboard)
  - index/graph/_global.json      (knowledge graph, all projects — KB_GRAPH_SPEC.md)
  - index/graph/<project>.json    (per-project partition; code + bridge layers merge in here later)
  - index/graph/_build-report.md  (graph counts + non-blocking notes)

Exit code: 0 on success (warnings allowed), 1 if any validation ERROR.

Usage:
  python3 scripts/build_index.py [--kb-root PATH] [--stale-after-days N] [--proposed-max-age-days N]

Requires: Python 3.9+, PyYAML.
"""

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is required: python3 -m pip install pyyaml (see scripts/README.md)")

sys.path.insert(0, str(Path(__file__).resolve().parent))  # kb_graph package lives next to this script
from kb_graph import build_graph_outputs  # noqa: E402

DEFAULT_VERIFIED_MAX_AGE_DAYS = 90
DEFAULT_PROPOSED_MAX_AGE_DAYS = 30  # ADR still `proposed` after this many days -> warning
PROPOSED_MAX_AGE_DAYS = DEFAULT_PROPOSED_MAX_AGE_DAYS  # overridden from CLI in main()

errors: list[str] = []
warnings: list[str] = []
integration_usage: dict[str, list] = {}  # integration value -> files using it (typo detection)
SECRET_NAME_MAX_LEN = 128
SECRET_KEYS = ("name", "location", "env_var", "envs", "role", "notes")


def err(path, msg):
    errors.append(f"ERROR   {path}: {msg}")


def warn(path, msg):
    warnings.append(f"WARNING {path}: {msg}")


def load_yaml(path: Path):
    try:
        with path.open(encoding="utf-8") as f:
            return yaml.safe_load(f)
    except yaml.YAMLError as e:
        err(path, f"invalid YAML: {e}")
        return None


def parse_frontmatter(path: Path):
    """Return (frontmatter dict | None, has_frontmatter bool)."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return None, False
    parts = text.split("\n---", 2)
    if len(parts) < 2:
        return None, False
    raw = parts[0].lstrip("-\n")
    try:
        fm = yaml.safe_load(raw)
    except yaml.YAMLError as e:
        err(path, f"invalid frontmatter YAML: {e}")
        return None, True
    if not isinstance(fm, dict):
        return None, True
    return fm, True


def check_vocab(path, field, value, vocab, vocab_key):
    """Validate a single value against a vocabulary list."""
    allowed = vocab.get(vocab_key, [])
    if value is not None and value not in allowed:
        err(path, f"{field}: unknown value '{value}' (allowed in vocabulary.yaml [{vocab_key}]: {allowed})")


def to_date(value):
    """Coerce YAML date/str to datetime.date, or None."""
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def validate_environments(path, envs, vocab):
    if envs is None:
        return
    if not isinstance(envs, dict):
        err(path, "environments must be a map keyed by env name (dev/prod/...), not a flat list")
        return
    for env_name, env in envs.items():
        if not isinstance(env, dict):
            err(path, f"environments.{env_name} must be a map")
            continue
        for field, vocab_key in (("runtime", "runtime"),
                                 ("access_control", "access_control"),
                                 ("deploy", "deploy")):
            if field in env:
                check_vocab(path, f"environments.{env_name}.{field}", env[field], vocab, vocab_key)


def validate_source_verification(path, fm, vocab):
    source = fm.get("source")
    verification = fm.get("verification")
    if source is not None:
        if not isinstance(source, dict):
            err(path, "source must be a map (origin/url/source_updated/imported)")
        else:
            check_vocab(path, "source.origin", source.get("origin"), vocab, "origin")
            if source.get("origin") is None:
                err(path, "source.origin is required when source is present")
        if verification is None:
            err(path, "verification block is required for imported files (source present)")
    if verification is not None:
        if not isinstance(verification, dict):
            err(path, "verification must be a map (status/verified_against/notes)")
        else:
            status = verification.get("status")
            if status is None:
                err(path, "verification.status is required")
            else:
                check_vocab(path, "verification.status", status, vocab, "verification_status")


def validate_secrets(path, fm, vocab):
    """`secrets:` block holds names and locations only — never values.

    Schema: list of {name, location, env_var?, envs?, role?, notes?}
    (see shared/decisions/2026-09-22-secrets-frontmatter-block-for-graph-layer.md).
    """
    secrets = fm.get("secrets")
    if secrets is None:
        return
    if not isinstance(secrets, list):
        err(path, "secrets must be a list of maps (name/location/env_var/envs/role)")
        return
    envs_declared = fm.get("environments")
    env_names = set(envs_declared.keys()) if isinstance(envs_declared, dict) else set()
    for i, s in enumerate(secrets):
        if not isinstance(s, dict):
            err(path, f"secrets[{i}] must be a map")
            continue
        name = s.get("name")
        if not name or not isinstance(name, str):
            err(path, f"secrets[{i}]: 'name' is required (secret id, not value)")
            continue
        if "=" in name or len(name) > SECRET_NAME_MAX_LEN or any(c.isspace() for c in name):
            err(path, f"secrets[{i}].name looks like a VALUE, not a secret id "
                      f"(no '=', no whitespace, max {SECRET_NAME_MAX_LEN} chars) — never store secret values in KB")
        if s.get("location") is None:
            err(path, f"secrets[{i}] ({name}): 'location' is required")
        else:
            check_vocab(path, f"secrets[{i}].location", s["location"], vocab, "secret_location")
        if "role" in s:
            check_vocab(path, f"secrets[{i}].role", s["role"], vocab, "secret_role")
        envs = s.get("envs")
        if envs is not None:
            if not isinstance(envs, list):
                err(path, f"secrets[{i}] ({name}): 'envs' must be a list")
            else:
                for e in envs:
                    if env_names and e not in env_names:
                        warn(path, f"secrets[{i}] ({name}): env '{e}' is not declared under environments")
        for key in s:
            if key not in SECRET_KEYS:
                warn(path, f"secrets[{i}] ({name}): unknown key '{key}' (allowed: {', '.join(SECRET_KEYS)})")


def validate_meta(path, meta, project_slug, vocab):
    if not isinstance(meta, dict):
        err(path, "_meta.yaml must be a YAML map")
        return
    if meta.get("project") != project_slug:
        err(path, f"project: '{meta.get('project')}' does not match folder name '{project_slug}'")
    repos = meta.get("repos")
    if repos is not None and isinstance(repos, dict):
        for comp, repo in repos.items():
            if not isinstance(repo, dict):
                err(path, f"repos.{comp} must be a map")
                continue
            if not repo.get("repo_url"):
                warn(path, f"repos.{comp}: missing repo_url (agents use it to map repo -> KB)")
            if "my_role" in repo:
                check_vocab(path, f"repos.{comp}.my_role", repo["my_role"], vocab, "my_role")


def validate_content_file(path, fm, project_slug, component, vocab):
    for field in ("project", "component", "scope"):
        if not fm.get(field):
            err(path, f"missing required frontmatter field '{field}'")
    if fm.get("project") and fm["project"] != project_slug:
        err(path, f"project: '{fm['project']}' does not match folder '{project_slug}'")
    if fm.get("component") and fm["component"] != component:
        err(path, f"component: '{fm['component']}' does not match folder '{component}'")
    if not fm.get("updated"):
        warn(path, "missing 'updated' field")
    validate_environments(path, fm.get("environments"), vocab)
    validate_secrets(path, fm, vocab)
    validate_source_verification(path, fm, vocab)
    integrations = fm.get("integrations")
    if isinstance(integrations, list):
        for value in integrations:
            integration_usage.setdefault(str(value), []).append(path)


def extract_title(path: Path):
    """Return the first H1 heading of the markdown body (after frontmatter), or None."""
    text = path.read_text(encoding="utf-8")
    body = text
    if text.startswith("---"):
        parts = text.split("\n---", 2)
        body = parts[1] if len(parts) >= 2 else ""
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return None


def resolve_adr_ref(adr_path: Path, ref) -> Path:
    """Resolve an ADR reference: bare slug (same folder) or relative path, '.md' optional."""
    ref = str(ref)
    if not ref.endswith(".md"):
        ref += ".md"
    return (adr_path.parent / ref).resolve()


def validate_adr_refs(path: Path, fm: dict):
    """related / supersedes must be lists of resolvable ADR refs; superseded_by a single ref."""
    for field in ("related", "supersedes", "tags"):
        value = fm.get(field)
        if value is not None and not isinstance(value, list):
            err(path, f"{field} must be a list")
    refs = []
    for field in ("related", "supersedes"):
        if isinstance(fm.get(field), list):
            refs += [(field, r) for r in fm[field]]
    if fm.get("superseded_by") is not None:
        refs.append(("superseded_by", fm["superseded_by"]))
    for field, ref in refs:
        if not resolve_adr_ref(path, ref).is_file():
            warn(path, f"{field}: referenced ADR not found: {ref}")


def validate_adr(path, fm, project_slug, component, vocab):
    if fm.get("project") and fm["project"] != project_slug:
        err(path, f"project: '{fm['project']}' does not match folder '{project_slug}'")
    adr_type = fm.get("type")
    if adr_type is None:
        err(path, "ADR missing required field 'type'")
    else:
        check_vocab(path, "type", adr_type, vocab, "adr_type")
    if not fm.get("date"):
        err(path, "ADR missing required field 'date'")
    status = fm.get("status")
    if status is None:
        err(path, "ADR missing required field 'status' (see vocabulary.yaml [adr_status])")
    else:
        check_vocab(path, "status", status, vocab, "adr_status")
    summary = fm.get("summary")
    if summary is None or not str(summary).strip():
        err(path, "ADR missing required field 'summary' (1-2 sentences, indexed into index/decisions.md)")
    if "commits" in fm:
        warn(path, "'commits' field was dropped 2026-09-16 (hashes on feature branches are unstable) — remove it; use 'prs' if needed")
    if status == "superseded" and not fm.get("superseded_by"):
        warn(path, "status superseded but no 'superseded_by' reference")
    if status == "proposed":
        adr_date = to_date(fm.get("date"))
        if adr_date is not None:
            age = (date.today() - adr_date).days
            if age > PROPOSED_MAX_AGE_DAYS:
                warn(path, f"still 'proposed' after {age} days — apply and flip to accepted, or reject")
    validate_adr_refs(path, fm)
    if component is None:
        # Project-level ADR must declare which components it touches.
        if not fm.get("affects"):
            warn(path, "project-level ADR missing 'affects: [component, ...]'")
    validate_source_verification(path, fm, vocab)


def file_entry(path: Path, kb_root: Path, fm: dict, title=None) -> dict:
    entry = {"path": str(path.relative_to(kb_root))}
    if title:
        entry["title"] = title
    for key in ("scope", "environments", "integrations", "secrets", "tags", "updated",
                "source", "verification", "type", "status", "date", "summary",
                "related", "supersedes", "superseded_by", "prs",
                "environments_affected", "affects"):
        if fm.get(key) is not None:
            value = fm[key]
            if isinstance(value, date):
                value = value.isoformat()
            entry[key] = value
    return entry


def scan(kb_root: Path, vocab: dict) -> dict:
    projects_dir = kb_root / "projects"
    index: dict = {}
    if not projects_dir.is_dir():
        return index

    for project_dir in sorted(p for p in projects_dir.iterdir() if p.is_dir()):
        slug = project_dir.name
        node: dict = {"components": {}, "decisions": []}

        meta_path = project_dir / "_meta.yaml"
        if meta_path.is_file():
            meta = load_yaml(meta_path)
            if meta is not None:
                validate_meta(meta_path, meta, slug, vocab)
                for key in ("client_dept", "pj_code", "repos", "urls"):
                    if isinstance(meta, dict) and meta.get(key) is not None:
                        node[key] = meta[key]
        else:
            warn(project_dir, "missing _meta.yaml")

        for md_path in sorted(project_dir.rglob("*.md")):
            rel_parts = md_path.relative_to(project_dir).parts
            fm, has_fm = parse_frontmatter(md_path)
            if fm is None:
                if not has_fm:
                    warn(md_path, "no frontmatter — file will not be indexed")
                continue

            if rel_parts[0] == "decisions":
                # Project-level ADR
                validate_adr(md_path, fm, slug, None, vocab)
                node["decisions"].append(file_entry(md_path, kb_root, fm, title=extract_title(md_path)))
            elif len(rel_parts) >= 3 and rel_parts[1] == "decisions":
                # Component-level ADR
                component = rel_parts[0]
                validate_adr(md_path, fm, slug, component, vocab)
                comp = node["components"].setdefault(component, {"files": [], "decisions": []})
                comp["decisions"].append(file_entry(md_path, kb_root, fm, title=extract_title(md_path)))
            elif len(rel_parts) == 1:
                # Project-level doc (e.g. overview.md) — index without component checks
                entry = file_entry(md_path, kb_root, fm)
                validate_source_verification(md_path, fm, vocab)
                node.setdefault("files", []).append(entry)
            else:
                component = rel_parts[0]
                if component == "assets":
                    continue
                validate_content_file(md_path, fm, slug, component, vocab)
                comp = node["components"].setdefault(component, {"files": [], "decisions": []})
                comp["files"].append(file_entry(md_path, kb_root, fm))

        index[slug] = node
    return index


def collect_verifications(index: dict):
    """Yield (project, entry) for every indexed file/ADR."""
    for slug, node in index.items():
        for entry in node.get("files", []) + node.get("decisions", []):
            yield slug, entry
        for comp in node.get("components", {}).values():
            for entry in comp.get("files", []) + comp.get("decisions", []):
                yield slug, entry


def build_verification_report(index: dict, stale_after_days: int) -> str:
    today = date.today()
    stats: dict = {}
    unverified_rows = []
    old_verified_rows = []

    for slug, entry in collect_verifications(index):
        s = stats.setdefault(slug, {"total": 0, "verified": 0, "unverified": 0,
                                    "partially-verified": 0, "stale": 0, "untracked": 0})
        s["total"] += 1
        verification = entry.get("verification") or {}
        status = verification.get("status")
        if status in ("verified", "unverified", "partially-verified", "stale"):
            s[status] += 1
        else:
            s["untracked"] += 1

        if status in ("unverified", "stale"):
            source = entry.get("source") or {}
            src_updated = to_date(source.get("source_updated"))
            unverified_rows.append((src_updated or date.min, slug, entry["path"], status,
                                    src_updated.isoformat() if src_updated else "?"))
        elif status == "verified":
            updated = to_date(entry.get("updated"))
            if updated is not None:
                age = (today - updated).days
                if age > stale_after_days:
                    old_verified_rows.append((age, slug, entry["path"],
                                              verification.get("verified_against") or "?"))

    unverified_rows.sort(key=lambda r: r[0])  # oldest source first
    old_verified_rows.sort(key=lambda r: -r[0])

    lines = [
        "# Verification report",
        "",
        f"> Generated by `scripts/build_index.py` on {today.isoformat()} — do not edit by hand.",
        "",
        "## Verified coverage per project",
        "",
        "| Project | Total | Verified | % | Partially | Unverified | Stale | No status |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    if not stats:
        lines.append("| _(no projects yet)_ | 0 | 0 | - | 0 | 0 | 0 | 0 |")
    for slug in sorted(stats):
        s = stats[slug]
        pct = f"{100 * s['verified'] / s['total']:.0f}%" if s["total"] else "-"
        lines.append(f"| {slug} | {s['total']} | {s['verified']} | {pct} "
                     f"| {s['partially-verified']} | {s['unverified']} | {s['stale']} | {s['untracked']} |")

    lines += ["", "## Unverified / stale files (oldest source first)", ""]
    if unverified_rows:
        lines += ["| Source updated | Project | File | Status |", "| --- | --- | --- | --- |"]
        for _, slug, path, status, src in unverified_rows:
            lines.append(f"| {src} | {slug} | {path} | {status} |")
    else:
        lines.append("_None._")

    lines += ["", f"## Verified but old (last `updated` > {stale_after_days} days ago)", ""]
    if old_verified_rows:
        lines += ["| Age (days) | Project | File | verified_against |", "| ---: | --- | --- | --- |"]
        for age, slug, path, against in old_verified_rows:
            lines.append(f"| {age} | {slug} | {path} | {against} |")
        lines.append("")
        lines.append("> Re-run a verify session against the current repo HEAD for these files.")
    else:
        lines.append("_None._")

    lines.append("")
    return "\n".join(lines)


def collect_decisions(index: dict):
    """Yield (project, component | None, entry) for every ADR."""
    for slug, node in index.items():
        for entry in node.get("decisions", []):
            yield slug, None, entry
        for comp_name, comp in node.get("components", {}).items():
            for entry in comp.get("decisions", []):
                yield slug, comp_name, entry


def _md_cell(value) -> str:
    text = " ".join(str(value if value is not None else "").split())
    return text.replace("|", "\\|")


def build_decisions_log(index: dict) -> str:
    """One row per ADR, newest first — lets agents answer 'which ADR covers X' without opening files."""
    today = date.today()
    rows = []
    for slug, comp, entry in collect_decisions(index):
        rows.append({
            "date": str(entry.get("date") or ""),
            "where": f"{slug} / {comp}" if comp else f"{slug} (project-level)",
            "type": entry.get("type") or "",
            "status": entry.get("status") or "",
            "title": entry.get("title") or Path(entry["path"]).stem,
            "summary": entry.get("summary") or "",
            "tags": ", ".join(entry.get("tags") or []),
            "path": entry["path"],
        })
    rows.sort(key=lambda r: (r["date"], r["path"]), reverse=True)

    counts: dict = {}
    for r in rows:
        counts[r["status"] or "?"] = counts.get(r["status"] or "?", 0) + 1
    count_text = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))

    def table(subset):
        lines = ["| Date | Project / component | Type | Status | Title | Summary | Tags |",
                 "| --- | --- | --- | --- | --- | --- | --- |"]
        for r in subset:
            link = f"[{_md_cell(r['title'])}](../{r['path']})"
            lines.append(f"| {r['date']} | {_md_cell(r['where'])} | {r['type']} | {r['status']} "
                         f"| {link} | {_md_cell(r['summary'])} | {_md_cell(r['tags'])} |")
        return lines

    lines = [
        "# Decision log — all ADRs",
        "",
        f"> Generated by `scripts/build_index.py` on {today.isoformat()} — do not edit by hand.",
        "> Read THIS file first for any question about decisions/ADRs (which ADR covers X,",
        "> which decisions are still open). Open the ADR file only when the summary is not enough.",
        "",
        f"Total: {len(rows)} ADR(s) — {count_text or 'none'}.",
        "",
        "## Open decisions (status: proposed)",
        "",
    ]
    proposed = [r for r in rows if r["status"] == "proposed"]
    lines += table(proposed) if proposed else ["_None._"]
    lines += ["", "## All decisions (newest first)", ""]
    lines += table(rows) if rows else ["_None._"]
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kb-root", default=None,
                        help="KB root directory (default: parent of this script)")
    parser.add_argument("--stale-after-days", type=int, default=DEFAULT_VERIFIED_MAX_AGE_DAYS,
                        help="days after which a verified file is flagged as old")
    parser.add_argument("--proposed-max-age-days", type=int, default=DEFAULT_PROPOSED_MAX_AGE_DAYS,
                        help="days after which an ADR still 'proposed' is flagged")
    args = parser.parse_args()
    global PROPOSED_MAX_AGE_DAYS
    PROPOSED_MAX_AGE_DAYS = args.proposed_max_age_days

    kb_root = Path(args.kb_root).resolve() if args.kb_root else Path(__file__).resolve().parent.parent

    vocab_path = kb_root / "shared" / "vocabulary.yaml"
    if not vocab_path.is_file():
        sys.exit(f"vocabulary file not found: {vocab_path}")
    vocab = load_yaml(vocab_path) or {}

    index = scan(kb_root, vocab)

    # Typo/alias detection for free-form `integrations:` values: warn when a value is used by exactly one
    # file AND is a string variant of another value in use (e.g. cloud-storage vs google-cloud-storage).
    # Values equal to a component name are cross-component references (graph edge INTEGRATES_WITH) — skipped.
    component_names = {comp for node in index.values() for comp in node.get("components", {})}
    for value, paths in sorted(integration_usage.items()):
        if len(paths) != 1 or value in component_names:
            continue
        variants = [o for o in integration_usage if o != value and (value in o or o in value)]
        if variants:
            warn(paths[0], f"integrations: '{value}' is used only in this file and resembles {variants} — typo or alias?")

    for line in warnings:
        print(line)
    for line in errors:
        print(line)

    if errors:
        print(f"\nFAILED: {len(errors)} error(s), {len(warnings)} warning(s). Index NOT written.")
        sys.exit(1)

    index_dir = kb_root / "index"
    index_dir.mkdir(exist_ok=True)

    index_doc = {
        "generated": date.today().isoformat(),
        "projects": index,
    }
    header = ("# AUTO-GENERATED by scripts/build_index.py — do not edit by hand.\n"
              "# Answers cross-project questions: project x component x env x attribute.\n")
    (index_dir / "projects.yaml").write_text(
        header + yaml.safe_dump(index_doc, allow_unicode=True, sort_keys=False, default_flow_style=False),
        encoding="utf-8")

    (index_dir / "verification-report.md").write_text(
        build_verification_report(index, args.stale_after_days), encoding="utf-8")

    (index_dir / "decisions.md").write_text(build_decisions_log(index), encoding="utf-8")

    # Knowledge graph + per-project partitions (derive-only, from the validated index above).
    graph_errors = build_graph_outputs(index, kb_root, index_dir / "graph", generated_at=date.today().isoformat())
    if graph_errors:
        for line in graph_errors:
            print(f"ERROR   graph: {line}")
        print(f"\nFAILED: graph build — {len(graph_errors)} error(s). Index written, graph NOT written.")
        sys.exit(1)

    n_projects = len(index)
    n_files = sum(1 for _ in collect_verifications(index))
    n_adrs = sum(1 for _ in collect_decisions(index))
    print(f"OK: {n_projects} project(s), {n_files} indexed file(s), {n_adrs} ADR(s), "
          f"{len(warnings)} warning(s). Wrote index/projects.yaml + index/decisions.md "
          f"+ index/verification-report.md + index/graph/ ({n_projects} partition(s) + _global.json)")


if __name__ == "__main__":
    main()

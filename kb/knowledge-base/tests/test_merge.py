"""G3 tests: code graphs merged into partitions with bridge edges (HAS_CODE, RESOLVES_TO, CALLS), isolation kept."""
import json
import shutil
from pathlib import Path

import pytest
import yaml

import build_index
import kb_graph
from kb_graph.code_graph import build_code_graph
from kb_graph.merge import match_route, normalize_path
from kb_graph.schema import Node, dumps

KB_MINI = Path(__file__).parent / "fixtures" / "kb-mini"
REPO_MINI = Path(__file__).parent / "fixtures" / "repo-mini"


def build_merged(tmp: Path, extra_code: dict | None = None) -> tuple[list[str], dict]:
    """Copy kb-mini, drop the repo-mini code graph in as alpha/api, run the full graph build."""
    kb = tmp / "kb"
    shutil.copytree(KB_MINI, kb)
    code_dir = kb / "graph" / "code"
    code_dir.mkdir(parents=True)
    (code_dir / "alpha--api.json").write_text(dumps(build_code_graph(REPO_MINI, "alpha", "api")), encoding="utf-8")
    for name, doc in (extra_code or {}).items():
        (code_dir / name).write_text(dumps(doc), encoding="utf-8")
    build_index.errors.clear(); build_index.warnings.clear(); build_index.integration_usage.clear()
    vocab = yaml.safe_load((kb / "shared" / "vocabulary.yaml").read_text(encoding="utf-8"))
    index = build_index.scan(kb, vocab)
    assert not build_index.errors, build_index.errors
    errors = kb_graph.build_graph_outputs(index, kb, kb / "index" / "graph", generated_at="2026-01-01")
    docs = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in (kb / "index" / "graph").glob("*.json")} if not errors else {}
    if not errors:
        docs["_report"] = (kb / "index" / "graph" / "_build-report.md").read_text(encoding="utf-8")
    return errors, docs


def edges(doc, etype):
    return {(e["src"], e["dst"]): e["props"] for e in doc["edges"] if e["type"] == etype}


@pytest.fixture(scope="module")
def merged(tmp_path_factory):
    errors, docs = build_merged(tmp_path_factory.mktemp("merge"))
    assert errors == []
    return docs


def test_has_code_and_header(merged):
    alpha = merged["alpha.json"]
    has_code = edges(alpha, "HAS_CODE")
    assert ("comp:alpha/api", "code:alpha/api:.") in has_code
    assert alpha["code_graphs"]["api"]["nodes"] > 0
    assert {n["layer"] for n in alpha["nodes"]} == {"knowledge", "code", "catalog"}
    assert {n["layer"] for n in merged["_global.json"]["nodes"]} == {"knowledge", "catalog"}  # no code internals in global
    assert {n["layer"] for n in merged["beta.json"]["nodes"]} == {"knowledge"}


def test_catalog_in_global(merged):
    g = merged["_global.json"]
    pk = edges(g, "USES_PACKAGE")
    assert pk[("comp:alpha/api", "pkg:express")]["version"] == "^4.18.2" and pk[("comp:alpha/api", "pkg:express")]["declared"] is True
    assert ("comp:alpha/api", "mw:verifyRecaptcha") in edges(g, "USES_MIDDLEWARE")
    assert edges(g, "USES_MIDDLEWARE")[("comp:alpha/api", "mw:verifyRecaptcha")]["routes"] == 2
    assert ("comp:alpha/api", "host:contact-api-123.asia-northeast1.run.app") in edges(g, "CALLS_HOST")
    assert ("comp:alpha/api", "envname:ZENDESK_TOKEN") in edges(g, "USES_ENV_NAME")
    comp = next(n for n in g["nodes"] if n["id"] == "comp:alpha/api")
    assert comp["props"]["code_summary"]["routes"] >= 6
    assert not any(n["layer"] == "code" for n in g["nodes"])


def test_resolves_to(merged):
    alpha = merged["alpha.json"]
    r = edges(alpha, "RESOLVES_TO")
    assert r[("envvar:alpha/api:ZENDESK_TOKEN", "secret:alpha/zendesk_secret_key")] == {"match": "declared"}
    assert ("envvar:alpha/api:RECAPTCHA_SECRET_KEY", "secret:alpha/RECAPTCHA_SECRET_KEY") not in r  # no such secret in KB
    assert "api:RECAPTCHA_SECRET_KEY" in merged["_report"]  # reported as secret-looking env without KB entry


def test_calls_env_resolved_relative_and_integration(merged):
    alpha = merged["alpha.json"]
    calls = edges(alpha, "CALLS")
    jp = calls[("http:alpha/api:POST {NEXT_PUBLIC_CONTACT_API_URL}jp/contact", "route:alpha/api:POST /api/jp/contact")]
    assert jp["match"] == "envvar-resolved" and jp["confidence"] == "high" and jp["envs"] == ["prod"]
    rel = calls[("http:alpha/api:GET /api/settings/", "route:alpha/api:GET /api/settings")]
    assert rel["match"] == "relative" and rel["confidence"] == "high"
    zendesk = calls[("http:alpha/api:POST {ZENDESK_BASE_URL}/api/v2/tickets.json", "intg:zendesk")]
    assert zendesk["match"] == "hostname" and zendesk["confidence"] == "medium"
    assert "GET <dynamic>" in merged["_report"] or "dynamic: 1" in merged["_report"]


def test_partition_refuses_foreign_code_ids(tmp_path):
    foreign = {"schema_version": 1, "layer": "code", "generated_at": "x", "generated_from": None, "generator": "t",
               "stats": {}, "nodes": [{"id": "code:alpha/api:.", "type": "CodeDir", "label": ".", "layer": "code", "props": {}, "evidence": None}],
               "edges": [], "repo": {}}
    errors, _ = build_merged(tmp_path, extra_code={"beta--site.json": foreign})
    assert errors and "foreign id" in errors[0]


def test_path_normalization():
    assert normalize_path("/api/jp/contact/") == "/api/jp/contact"
    assert normalize_path("/{locale}/news/{id}") == "/{p}/news/{p}"
    assert normalize_path("/x/:id") == "/x/{p}"
    assert normalize_path("/{locale}/{*rest}") == "/{p}/{*}"
    routes = [Node("route:a/b:GET /{locale}/{*rest}", "Route", "", "code", {"method": "GET", "pattern": "/{locale}/{*rest}"}),
              Node("route:a/b:GET /{locale}/faq", "Route", "", "code", {"method": "GET", "pattern": "/{locale}/faq"})]
    assert match_route("GET", "/ja/faq", routes)[1:] == ("exact", "high")
    assert match_route("GET", "/ja/anything/deep", routes)[1:] == ("prefix", "medium")
    assert match_route("POST", "/ja/faq", routes)[0] is None

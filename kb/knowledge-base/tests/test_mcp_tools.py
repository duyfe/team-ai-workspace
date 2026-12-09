"""G4 tests: the four kb-graph tools on the merged fixture (kb-mini + repo-mini), incl. isolation (plan §7)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kb-mcp"))
from graph_store import GraphStore  # noqa: E402
from tools import Tools  # noqa: E402
from test_merge import build_merged  # noqa: E402


@pytest.fixture(scope="module")
def tools(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("mcp")
    errors, _ = build_merged(tmp)
    assert errors == []
    return Tools(GraphStore(tmp / "kb" / "index" / "graph", {}), budget=2000)


def test_entity_exact_and_fuzzy(tools):
    r = tools.kb_entity("comp:alpha/api", "alpha")
    assert r["matches"][0]["node"]["id"] == "comp:alpha/api"
    assert any(s["type"] == "HAS_CODE" and s["dir"] == "out" for s in r["matches"][0]["edge_summary"])
    assert isinstance(tools.kb_neighbors("comp:alpha/api", "alpha")["edges"][0], list)  # compact edge [src, TYPE, dst, props?]
    assert r["code_graph_stale"] == "unknown"  # no repo configured
    r = tools.kb_entity("contact", "alpha")
    assert r["matches"]
    r = tools.kb_entity("does-not-exist-xyz", "alpha")
    assert r["not_found"] is True


def test_isolation_7_1_to_7_4(tools):
    r = tools.kb_neighbors("comp:alpha/web", "alpha", depth=3)
    assert not [n for n in r["nodes"] if "beta" in n["id"]]
    r = tools.kb_entity("web", "beta")  # beta has intg:web, alpha has comp:alpha/web
    assert all(project_or_shared(m["node"]["id"]) in ("beta", None) for m in r["matches"])
    assert "alpha" in r.get("found_in_other_project", [])
    r = tools.kb_impact("runtime:cloud-run", "alpha")
    assert all(project_or_shared(i["id"]) in ("alpha", None) for g in r["impacted"] for i in g["items"])
    assert any(i["id"].startswith("env:alpha/") for g in r["impacted"] for i in g["items"])
    r = tools.kb_neighbors("comp:alpha/api", "*", depth=2)
    assert all(n["type"] not in ("CodeFile", "Symbol", "Route") for n in r["nodes"])  # project="*" never returns code
    assert not [n for n in tools.kb_find(type="Package", project="beta")["matches"] if "alpha" in json.dumps(n)]
    assert "error" in tools.kb_neighbors("route:alpha/api:POST /api/jp/contact", "*")


def project_or_shared(node_id):
    from tools import project_of
    return project_of(node_id)


def test_neighbors_architecture_chain(tools):
    r = tools.kb_neighbors("comp:alpha/api", "alpha", depth=3, edge_types=["HAS_CODE", "CONTAINS", "ROUTES_TO", "WRAPPED_BY", "ENTRYPOINT"], limit_nodes=40)
    ids = {n["id"] for n in r["nodes"]}
    assert "route:alpha/api:POST /api/jp/contact" in ids
    assert any(n["type"] == "Collapsed" for n in r["nodes"]) or len(ids) <= 40
    assert r["nodes"][0]["evidence"] is not None


def test_impact_secret(tools):
    r = tools.kb_impact("secret:alpha/zendesk_secret_key", "alpha")
    items = {i["id"]: i for g in r["impacted"] for i in g["items"]}
    assert "envvar:alpha/api:ZENDESK_TOKEN" in items
    assert "comp:alpha/api" in items and "comp:alpha/infra" in items
    assert "code:alpha/api:apps/api/src/app.ts" in items
    assert items["code:alpha/api:apps/api/src/app.ts"]["path"].startswith("file → USES_ENV → envvar → RESOLVES_TO → secret")


def test_trace_form_to_service(tools):
    r = tools.kb_trace("alpha", "ContactForm")
    assert r["paths"], r
    types = [h.get("edge") for h in r["paths"][0]["hops"]]
    ids = [h["node"]["id"] for h in r["paths"][0]["hops"]]
    assert "CALLS_HTTP" in types and "CALLS" in types and "ROUTES_TO" in types
    assert "route:alpha/api:POST /api/jp/contact" in ids
    assert any("contactController" in i for i in ids)  # fixture has no service file: path bottoms out at controller / its env var
    assert r["caveats"][0].startswith("trace tĩnh")
    r2 = tools.kb_trace("alpha", "ContactForm", to_node="route:alpha/api:POST /api/jp/contact")
    assert r2["paths"] and r2["paths"][0]["hops"][-1]["node"]["id"] == "route:alpha/api:POST /api/jp/contact"
    assert "error" in tools.kb_trace("*", "ContactForm")


def test_budget(tools):
    r = tools.kb_neighbors("comp:alpha/api", "alpha", depth=3, limit_nodes=500)
    import json
    assert len(json.dumps(r, ensure_ascii=False)) // 4 <= 2000 + 200 or r["truncated"]


def test_find_and_compare_cross_project(tools):
    r = tools.kb_find(query="^express$", type="Package")
    assert r["matches"] and r["matches"][0]["id"] == "pkg:express"
    assert r["matches"][0]["projects"] == ["alpha"]
    assert r["matches"][0]["used_by"][0]["props"]["version"] == "^4.18.2"
    r = tools.kb_find(type="Middleware", query="recaptcha")
    assert any(m["id"] == "mw:verifyRecaptcha" for m in r["matches"])
    r = tools.kb_find(props={"version": r"\^4"}, type="Package")
    assert r["matches"] == []  # props filter applies to node props, not edge props → categories have none
    r = tools.kb_compare("Middleware", query="recaptcha|json")
    assert {row["component"] for row in r["rows"]} == {"api"} and all("routes" in row for row in r["rows"])
    r = tools.kb_find(query="ZENDESK", type="EnvVarName")
    assert r["matches"][0]["used_by"][0]["component"] == "api"
    # partition scope still reaches code internals
    r = tools.kb_find(query="contactController", type="Symbol", project="alpha")
    assert r["matches"] and r["matches"][0]["project"] == "alpha"


def test_sql_readonly_and_status(tools):
    r = tools.kb_sql("alpha", "SELECT method, pattern FROM v_route ORDER BY pattern")
    assert r["columns"] == ["method", "pattern"] and ["POST", "/api/jp/contact"] in r["rows"]
    r = tools.kb_sql("*", "SELECT n.label, json_extract(e.props,'$.version') v FROM edges e JOIN nodes n ON n.id=e.dst WHERE e.type='USES_PACKAGE' AND n.label='express'")
    assert r["rows"] == [["express", "^4.18.2"]]
    r = tools.kb_sql("alpha", "WITH RECURSIVE up(id, d) AS (SELECT 'secret:alpha/zendesk_secret_key', 0 UNION ALL SELECT e.src, d+1 FROM edges e JOIN up ON e.dst = up.id WHERE d < 3) SELECT DISTINCT id FROM up")
    assert any("envvar:alpha/api:ZENDESK_TOKEN" in row for row in r["rows"])
    for bad in ("DROP TABLE nodes", "SELECT 1; SELECT 2", "PRAGMA writable_schema=1", "ATTACH 'x' AS y", "UPDATE nodes SET label='x'"):
        assert "error" in tools.kb_sql("alpha", bad)
    assert "error" in tools.kb_sql("beta", "SELECT * FROM nodes WHERE id LIKE 'comp:alpha%'") or tools.kb_sql("beta", "SELECT * FROM nodes WHERE id LIKE 'comp:alpha%'")["rows"] == []
    s = tools.kb_status()
    assert s["kb_index_stale"] is False and set(s["projects"]) == {"alpha", "beta"}
    assert any(c["component"] == "api" for c in s["code_graphs"])


# ---- 2026-09-24: index/ is generated and untracked, so a fresh clone has no partitions at all.
# The "no graph partition" error must then be distinguishable from "this project is not in the KB",
# or an agent falls back to scanning source repos (AGENTS.md §1.4).
def test_missing_index_reports_stale_not_plain_not_found(tmp_path):
    kb_root = tmp_path / "kb"
    (kb_root / "projects" / "alpha").mkdir(parents=True)
    (kb_root / "projects" / "alpha" / "architecture.md").write_text("# doc", encoding="utf-8")
    graph_dir = kb_root / "index" / "graph"
    graph_dir.mkdir(parents=True)
    empty = Tools(GraphStore(graph_dir, {}, kb_root=kb_root), budget=2000)

    for result in (empty.kb_entity("anything"),
                   empty.kb_entity("anything", "alpha"),
                   empty.kb_trace("alpha", "comp:alpha/api"),
                   empty.kb_impact("comp:alpha/api", "alpha")):
        assert result.get("kb_index_stale") is True, result
        assert "kb_refresh" in json.dumps(result, ensure_ascii=False)

    assert empty.kb_status()["kb_index_stale"] is True

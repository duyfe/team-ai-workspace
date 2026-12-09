"""G1 tests: knowledge graph derivation, per-project partitions, isolation (plan §7 knowledge-only), determinism."""
import json
from pathlib import Path

import pytest
import yaml

import build_index
import kb_graph
from kb_graph import ids
from kb_graph.partition import partition
from kb_graph.schema import Edge, Evidence, Graph, Node

FIXTURE = Path(__file__).parent / "fixtures" / "kb-mini"


def load_index():
    build_index.errors.clear()
    build_index.warnings.clear()
    build_index.integration_usage.clear()
    vocab = yaml.safe_load((FIXTURE / "shared" / "vocabulary.yaml").read_text(encoding="utf-8"))
    index = build_index.scan(FIXTURE, vocab)
    assert not build_index.errors, build_index.errors
    return index


def build(out_dir: Path) -> dict:
    errors = kb_graph.build_graph_outputs(load_index(), FIXTURE, out_dir, generated_at="2026-01-01")
    assert errors == []
    return {p.name: json.loads(p.read_text(encoding="utf-8")) for p in out_dir.glob("*.json")}


def node_ids(doc):
    return {n["id"] for n in doc["nodes"]}


def edges(doc, etype=None):
    return [(e["src"], e["type"], e["dst"]) for e in doc["edges"] if etype is None or e["type"] == etype]


@pytest.fixture(scope="module")
def graphs(tmp_path_factory):
    return build(tmp_path_factory.mktemp("graph"))


def test_files_written(graphs):
    assert set(graphs) == {"_global.json", "alpha.json", "beta.json"}
    assert graphs["_global.json"]["layer"] == "knowledge"
    assert graphs["alpha.json"]["layer"] == "merged"


def test_knowledge_nodes_and_edges(graphs):
    g = graphs["_global.json"]
    ids_ = node_ids(g)
    assert {"proj:alpha", "proj:beta", "comp:alpha/web", "comp:alpha/api", "comp:alpha/infra", "comp:beta/site",
            "env:alpha/web@dev", "env:alpha/web@prod", "runtime:cloud-run", "gcp:alpha-prod-gcp",
            "intg:contentful", "intg:zendesk", "secret:alpha/zendesk_secret_key", "secret:alpha/GCP_CRED",
            "adr:projects/alpha/api/decisions/2026-01-01-use-zendesk.md", "dev:dev-a", "doc:" } - ids_ == {"doc:"}
    assert sum(1 for i in ids_ if i.startswith("doc:")) == 1  # only the confluence source, not repo-code
    assert ("proj:alpha", "HAS_COMPONENT", "comp:alpha/web") in edges(g)
    assert ("comp:alpha/web", "HAS_ENV", "env:alpha/web@dev") in edges(g)
    assert ("env:alpha/web@dev", "RUNS_ON", "runtime:cloud-run") in edges(g)
    assert ("env:alpha/web@prod", "HOSTED_IN", "gcp:alpha-prod-gcp") in edges(g)
    assert ("comp:alpha/web", "AUTHORED_BY", "dev:dev-a") in edges(g)
    assert ("adr:projects/alpha/api/decisions/2026-01-01-use-zendesk.md", "AFFECTS", "comp:alpha/api") in edges(g)
    assert ("comp:alpha/api", "SOURCED_FROM", next(i for i in ids_ if i.startswith("doc:"))) in edges(g)
    assert "Commit" not in g["stats"]["node_types"]


def test_integration_resolves_to_component_in_same_project(graphs):
    g = graphs["_global.json"]
    assert ("comp:alpha/web", "INTEGRATES_WITH", "comp:alpha/api") in edges(g)
    assert ("comp:alpha/api", "INTEGRATES_WITH", "comp:alpha/web") in edges(g)
    assert "intg:api" not in node_ids(g)
    # beta declares `web` too, but web is alpha's component → stays an Integration node, no cross-project edge
    assert ("comp:beta/site", "INTEGRATES_WITH", "intg:web") in edges(g)
    assert ("comp:beta/site", "INTEGRATES_WITH", "comp:alpha/web") not in edges(g)


def test_secrets(graphs):
    g = graphs["_global.json"]
    assert ("comp:alpha/api", "USES_SECRET", "secret:alpha/zendesk_secret_key") in edges(g)
    assert ("comp:alpha/infra", "DEFINES_SECRET", "secret:alpha/zendesk_secret_key") in edges(g)
    assert ("secret:alpha/zendesk_secret_key", "STORED_IN", "gcp:alpha-prod-gcp") in edges(g)
    assert not [e for e in edges(g, "STORED_IN") if e[0] == "secret:alpha/GCP_CRED"]
    secret = next(n for n in g["nodes"] if n["id"] == "secret:alpha/zendesk_secret_key")
    assert sorted(secret["props"]["roles"]) == ["defines", "uses"]
    assert secret["props"]["env_vars"] == ["ZENDESK_TOKEN"]
    uses = next(e for e in g["edges"] if e["type"] == "USES_SECRET" and e["dst"] == "secret:alpha/zendesk_secret_key")
    assert uses["props"] == {"location": "secret-manager", "env_var": "ZENDESK_TOKEN"}


def test_evidence_lines_and_verification(graphs):
    g = graphs["_global.json"]
    has_env = next(e for e in g["edges"] if e["type"] == "HAS_ENV" and e["dst"] == "env:alpha/web@dev")
    assert has_env["evidence"] == {"file": "projects/alpha/web/architecture.md", "line": 6,
                                   "source_url": None, "verification": "verified", "commit": None}
    uses = next(e for e in g["edges"] if e["type"] == "USES_SECRET" and e["dst"] == "secret:alpha/zendesk_secret_key")
    assert uses["evidence"]["line"] == 14
    assert uses["evidence"]["verification"] == "unverified"  # api/env-vars.md is an unverified confluence import
    comp = next(n for n in g["nodes"] if n["id"] == "comp:alpha/web")
    assert comp["evidence"]["file"] == "projects/alpha/_meta.yaml"
    assert comp["evidence"]["verification"] == "untracked"
    assert comp["props"]["repo_url"] == "https://github.com/example/alpha-web"
    assert "architecture" in comp["props"]["scopes"]


def test_isolation_knowledge_only(graphs):
    """Plan §7.1 / 7.3 / 7.4 on the knowledge layer."""
    alpha, beta, glob = graphs["alpha.json"], graphs["beta.json"], graphs["_global.json"]
    assert not [i for i in node_ids(alpha) if "beta" in i]
    assert not [i for i in node_ids(beta) if "alpha" in i]
    assert not [e for e in edges(alpha) if "beta" in e[0] or "beta" in e[2]]
    # category nodes replicated into every partition that uses them
    assert "runtime:cloud-run" in node_ids(alpha) and "runtime:cloud-run" in node_ids(beta)
    assert "intg:contentful" in node_ids(alpha) and "intg:contentful" in node_ids(beta)
    # 7.3: impact on runtime:cloud-run inside alpha only reaches alpha EnvInstances
    assert all(src.startswith("env:alpha/") for src, _, dst in edges(alpha, "RUNS_ON"))
    # 7.4: `project="*"` is served from _global.json → knowledge layer only
    assert {n["layer"] for n in glob["nodes"]} == {"knowledge"}
    assert set(node_ids(alpha) | node_ids(beta)) <= node_ids(glob)


def test_determinism(tmp_path):
    a = build(tmp_path / "a")
    b = build(tmp_path / "b")
    for name in a:
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()


def test_partition_refuses_cross_project_edge():
    g = Graph()
    ev = Evidence(file="x")
    g.add_node(Node("comp:alpha/web", "Component", "web", "knowledge", {}, ev))
    g.add_node(Node("comp:beta/site", "Component", "site", "knowledge", {}, ev))
    g.add_edge(Edge("comp:alpha/web", "comp:beta/site", "INTEGRATES_WITH", {}, ev))
    _, errors = partition(g)
    assert errors and "cross-project" in errors[0]


def test_duplicate_id_conflicting_type_is_error():
    g = Graph()
    g.add_node(Node("comp:alpha/web", "Component", "web", "knowledge", {}, None))
    g.add_node(Node("comp:alpha/web", "Secret", "web", "knowledge", {}, None))
    assert g.errors and "conflicting type" in g.errors[0]


def test_project_of():
    assert ids.project_of("comp:beta/beta-contact") == "beta"
    assert ids.project_of("env:acme/acme-web@prod") == "acme"
    assert ids.project_of("secret:acme/zendesk_secret_key") == "acme"
    assert ids.project_of("adr:projects/acme/acme-web/decisions/x.md") == "acme"
    assert ids.project_of("code:acme/acme-web:apps/frontend/src/a.ts") == "acme"
    assert ids.project_of("route:acme/acme-contact-api:POST /api/jp/contact") == "acme"
    assert ids.project_of("gcp:acme-web-prod-gcp") is None
    assert ids.project_of("runtime:cloud-run") is None
    assert ids.project_of("proj:acme") == "acme"

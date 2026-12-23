"""G2 tests on tests/fixtures/repo-mini: a 2-app workspace (Express API with mounted routers, Next.js app)."""
import json
from pathlib import Path

import pytest

from kb_graph.code_graph import build_code_graph
from kb_graph.schema import dumps

FIXTURE = Path(__file__).parent / "fixtures" / "repo-mini"
S = "test/repo-mini"  # project/component scope used in ids


@pytest.fixture(scope="module")
def doc():
    return build_code_graph(FIXTURE, "test", "repo-mini")


def ids(doc, ntype=None):
    return {n["id"] for n in doc["nodes"] if ntype is None or n["type"] == ntype}


def edges(doc, etype=None):
    return {(e["src"], e["type"], e["dst"]) for e in doc["edges"] if etype is None or e["type"] == etype}


def node(doc, node_id):
    return next(n for n in doc["nodes"] if n["id"] == node_id)


def test_header_and_detection(doc):
    assert doc["layer"] == "code" and doc["generated_from"] is None  # fixture is not a git toplevel → fs mode
    assert doc["extractors"] == ["env_scan", "express", "http_call", "nextjs", "ts_js"]
    assert [r["name"] for r in doc["repo"]["app_roots"]] == ["@apps/api", "@apps/web"]
    assert not doc["stats"].get("errors")


def test_express_routes_with_mount_prefix(doc):
    routes = ids(doc, "Route")
    assert f"route:{S}:GET /api/health" in routes
    assert f"route:{S}:POST /api/jp/contact" in routes
    assert f"route:{S}:POST /api/en/contact" in routes
    jp = node(doc, f"route:{S}:POST /api/jp/contact")
    assert jp["props"]["mount_chain"] == ["/api/jp/contact"]
    assert jp["props"]["handler"] == "contactController.submit"
    assert "verifyRecaptcha" in jp["props"]["middlewares"]
    assert "express.json()" in jp["props"]["middlewares"]  # inherited app-level external middleware, name only
    e = edges(doc)
    assert (f"route:{S}:POST /api/jp/contact", "ROUTES_TO", f"sym:{S}:apps/api/src/modules/contact/contactController.ts#contactController") in e
    assert (f"route:{S}:POST /api/jp/contact", "WRAPPED_BY", f"sym:{S}:apps/api/src/middleware/recaptcha.ts#verifyRecaptcha") in e
    assert (f"code:{S}:apps/api/src/modules/contact/contactRoutes.ts", "CONTAINS", f"route:{S}:POST /api/en/contact") in e
    assert doc["stats"].get("unmounted_routers", 0) == 0
    assert doc["stats"].get("skipped_dynamic", 0) == 0


def test_imports_and_heritage(doc):
    e = edges(doc, "IMPORTS")
    assert (f"code:{S}:apps/api/src/routes/index.ts", "IMPORTS", f"code:{S}:apps/api/src/modules/contact/contactRoutes.ts") in e  # @/ alias via baseUrl
    assert (f"code:{S}:apps/api/src/routes/index.ts", "IMPORTS", "pkg:express") in e
    assert (f"code:{S}:apps/web/src/app/[locale]/contact/page.tsx", "IMPORTS", f"code:{S}:apps/web/src/components/contact-form.tsx") in e
    assert (f"sym:{S}:apps/api/src/modules/contact/contactController.ts#ContactController", "EXTENDS",
            f"sym:{S}:apps/api/src/modules/contact/contactController.ts#BaseController") in edges(doc, "EXTENDS")
    assert doc["stats"].get("unresolved_imports", 0) == 0
    sym = node(doc, f"sym:{S}:apps/api/src/middleware/recaptcha.ts#verifyRecaptcha")
    assert sym["props"]["kind"] == "function" and sym["props"]["exported"] is True
    assert sym["props"]["signature"].startswith("export async function verifyRecaptcha(")
    assert sym["props"]["loc"] == "apps/api/src/middleware/recaptcha.ts:1"


def test_nextjs_routes_and_middleware(doc):
    routes = ids(doc, "Route")
    assert f"route:{S}:GET /" in routes  # (home) group dropped
    assert f"route:{S}:GET /{{locale}}/contact" in routes
    assert f"route:{S}:GET /api/settings" in routes
    mw = f"sym:{S}:apps/web/src/middleware.ts#middleware"
    wrapped = {src for src, _, dst in edges(doc, "WRAPPED_BY") if dst == mw}
    assert wrapped == {f"route:{S}:GET /", f"route:{S}:GET /{{locale}}/contact"}  # matcher excludes /api
    assert (f"route:{S}:GET /{{locale}}/contact", "ROUTES_TO", f"sym:{S}:apps/web/src/app/[locale]/contact/page.tsx#ContactPage") in edges(doc, "ROUTES_TO")
    assert (f"route:{S}:GET /api/settings", "ROUTES_TO", f"sym:{S}:apps/web/src/app/api/settings/route.ts#GET") in edges(doc, "ROUTES_TO")
    assert node(doc, f"route:{S}:GET /")["props"]["app_root"] == "apps/web"


def test_http_calls(doc):
    calls = ids(doc, "HttpCall")
    contact = f"http:{S}:POST {{NEXT_PUBLIC_CONTACT_API_URL}}jp/contact"
    assert contact in calls
    assert node(doc, contact)["props"]["base"] == "envvar:NEXT_PUBLIC_CONTACT_API_URL"
    assert f"http:{S}:GET /api/settings/" in calls
    assert node(doc, f"http:{S}:GET /api/settings/")["props"]["base"] == "relative"
    assert f"http:{S}:GET <dynamic>" in calls
    zendesk = f"http:{S}:POST {{ZENDESK_BASE_URL}}/api/v2/tickets.json"
    assert zendesk in calls
    assert (f"sym:{S}:apps/web/src/components/contact-form.tsx#ContactForm", "CALLS_HTTP", contact) in edges(doc, "CALLS_HTTP")
    assert (f"sym:{S}:apps/api/src/modules/contact/contactController.ts#ContactController", "CALLS_HTTP", zendesk) in edges(doc, "CALLS_HTTP")
    assert doc["stats"]["dynamic_calls"] == 1 and doc["stats"]["http_calls"] == 4


def test_env_vars_url_only(doc):
    env = ids(doc, "EnvVar")
    assert f"envvar:{S}:NEXT_PUBLIC_CONTACT_API_URL" in env
    assert f"envvar:{S}:RECAPTCHA_SECRET_KEY" in env  # used in code → node exists, but no value anywhere
    assert f"envvar:{S}:API_KEY" not in env  # only in env file, never read by code
    contact = node(doc, f"envvar:{S}:NEXT_PUBLIC_CONTACT_API_URL")
    assert contact["props"]["url_values"] == {"apps/web/src/environments/development.env": "https://contact-api-123.asia-northeast1.run.app/api/"}
    zendesk = node(doc, f"envvar:{S}:ZENDESK_BASE_URL")
    assert zendesk["props"]["url_values"] == {"apps/api/environments/development.yml": "https://mini.zendesk.com"}
    assert "url_values" not in node(doc, f"envvar:{S}:RECAPTCHA_SECRET_KEY")["props"]
    assert (f"code:{S}:apps/api/src/middleware/recaptcha.ts", "USES_ENV", f"envvar:{S}:IS_LOCAL") in edges(doc, "USES_ENV")
    payload = dumps(doc)
    for forbidden in ("must-never-appear", "sk-live", "user:pw", "value-must"):
        assert forbidden not in payload
    assert doc["stats"]["env_values_rejected"] >= 3


def test_structure_and_entrypoint(doc):
    e = edges(doc)
    assert (f"code:{S}:apps/api", "ENTRYPOINT", f"code:{S}:apps/api/src/app.ts") in e  # dist/app.js → src/app.ts
    assert (f"code:{S}:.", "CONTAINS", f"code:{S}:apps") in e
    assert (f"code:{S}:apps/api/src", "CONTAINS", f"code:{S}:apps/api/src/app.ts") in e
    assert node(doc, f"code:{S}:apps/web")["props"] == {"workspace": "@apps/web", "app_root": True}
    assert node(doc, f"code:{S}:apps/api/environments/development.yml")["type"] == "CodeFile"
    assert "loc" in node(doc, f"code:{S}:apps/api/src/app.ts")["props"]


def test_determinism_and_no_bodies():
    a = dumps(build_code_graph(FIXTURE, "test", "repo-mini"))
    b = dumps(build_code_graph(FIXTURE, "test", "repo-mini"))
    assert a == b
    assert "res.json({ ok: true })" not in a  # bodies are never stored

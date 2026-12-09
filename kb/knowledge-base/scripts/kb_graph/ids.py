"""Node ID conventions — KB_GRAPH_SPEC.md §2.3.

Slug/path segments are lowercased; symbol, env-var and secret names keep their case.
Component = repo name from _meta.yaml (may contain dots, e.g. comp:beta/beta-contact).
"""
from __future__ import annotations

import hashlib

# Category nodes shared by every partition (no owning project).
SHARED_PREFIXES = ("runtime:", "gcp:", "intg:", "dev:", "doc:", "pkg:", "mw:", "host:", "tfres:", "envname:")


def norm(value) -> str:
    return str(value).strip().lower()


def project_id(slug) -> str:
    return f"proj:{norm(slug)}"


def component_id(slug, comp) -> str:
    return f"comp:{norm(slug)}/{norm(comp)}"


def env_id(slug, comp, env) -> str:
    return f"env:{norm(slug)}/{norm(comp)}@{norm(env)}"


def runtime_id(value) -> str:
    return f"runtime:{norm(value)}"


def gcp_id(value) -> str:
    return f"gcp:{norm(value)}"


def integration_id(value) -> str:
    return f"intg:{norm(value)}"


def secret_id(slug, name) -> str:
    return f"secret:{norm(slug)}/{str(name).strip()}"


def adr_id(rel_path) -> str:
    return "adr:" + str(rel_path).replace("\\", "/")


def doc_id(url) -> str:
    return "doc:" + hashlib.sha1(str(url).strip().encode("utf-8")).hexdigest()[:8]


def dev_id(handle) -> str:
    return f"dev:{norm(handle)}"


def project_of(node_id: str) -> str | None:
    """Project slug an id belongs to, or None for shared/category nodes."""
    if node_id.startswith(SHARED_PREFIXES):
        return None
    kind, _, rest = node_id.partition(":")
    if kind == "proj":
        return rest
    if kind == "adr":
        parts = rest.split("/")
        return parts[1] if len(parts) > 2 and parts[0] == "projects" else None
    if kind == "ctype":
        return rest.split(":", 1)[0]
    # comp/env/secret/code/sym/route/envvar/http → "<proj>/<...>"
    return rest.split("/", 1)[0] if "/" in rest else None

#!/usr/bin/env python3
"""Export Confluence pages to _imports/raw/.

Modes (exactly one required):
  --page-ids ID [ID ...]   export exactly these pages (no link/child traversal)
  --parent-page-id ID      export the page AND all its descendants in the page tree
  --space-key KEY          export every page in the space

Options:
  --project SLUG           save into _imports/raw/<SLUG>/ ; SLUG must be an existing
                           folder under projects/ (guards against typos — run the
                           repo excavation first). Folder location IS the doc->project
                           mapping, so getting it right matters.
  --follow-links           additionally export pages linked from the body of exported
                           pages (depth 1, same space only, deduped; prints the list
                           of followed pages for review)
  --out DIR                explicit output dir (mutually exclusive with --project)

For each page, saves:
  - <page-id>-<slug>.html   (body.storage — raw storage format)
  - <page-id>-<slug>.json   (metadata incl. version.when -> use as source_updated)

Credentials via environment variables (never hardcoded):
  CONFLUENCE_BASE_URL   e.g. https://<site>.atlassian.net/wiki
  CONFLUENCE_EMAIL      Atlassian account email
  CONFLUENCE_API_TOKEN  API token (https://id.atlassian.com/manage-profile/security/api-tokens)

Examples:
  python3 scripts/export_confluence.py --project delta --parent-page-id <page-id> --follow-links
  python3 scripts/export_confluence.py --page-ids 12345 67890
  python3 scripts/export_confluence.py --space-key PROJ

Stdlib only (urllib) — no extra dependencies.
"""

import argparse
import base64
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PAGE_FIELDS = "body.storage,version,space,history,_links"

# Fail fast instead of waiting out the OS-level TCP timeout (~75s on macOS),
# and retry transient network errors (VPN reconnect, flaky wifi).
REQUEST_TIMEOUT = 30
MAX_ATTEMPTS = 3
RETRY_BACKOFF = 3  # seconds, multiplied by attempt number

# Matches modern URLs (/pages/<id>/...) and legacy links (viewpage.action?pageId=<id>)
LINK_ID_RE = re.compile(r"(?:/pages/|pageId=)(\d+)")
# Matches storage-format internal links: <ac:link><ri:page ri:content-title="..." /></ac:link>
LINK_TITLE_RE = re.compile(r'<ri:page[^>]*ri:content-title="([^"]+)"')


def get_env(name):
    value = os.environ.get(name)
    if not value:
        sys.exit(f"missing environment variable {name} (see script docstring)")
    return value


def api_get(base_url, auth_header, path, params=None, fatal=True):
    url = f"{base_url.rstrip('/')}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "Authorization": auth_header,
        "Accept": "application/json",
    })
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            msg = f"HTTP {e.code} on {url}: {e.read().decode('utf-8', 'replace')[:300]}"
            break
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            reason = getattr(e, "reason", e)
            msg = f"network error on {url}: {reason}"
            if attempt < MAX_ATTEMPTS:
                print(f"{msg} — retry {attempt}/{MAX_ATTEMPTS - 1}")
                time.sleep(RETRY_BACKOFF * attempt)
                continue
            msg += (" (check VPN / network access to the Confluence site;"
                    " CONFLUENCE_BASE_URL must include the /wiki suffix)")
    if fatal:
        sys.exit(msg)
    print(f"skip: {msg}")
    return None


def slugify(title):
    slug = re.sub(r"[^\w\s-]", "", title or "", flags=re.UNICODE).strip().lower()
    slug = re.sub(r"[\s_]+", "-", slug)
    return slug[:60] or "untitled"


def page_space(page):
    return (page.get("space") or {}).get("key")


def page_body(page):
    return (page.get("body", {}).get("storage", {}) or {}).get("value", "")


def save_page(page, out_dir: Path):
    page_id = page["id"]
    base = out_dir / f"{page_id}-{slugify(page.get('title', ''))}"

    base.with_suffix(".html").write_text(page_body(page), encoding="utf-8")

    meta = {
        "id": page_id,
        "title": page.get("title"),
        "space": page_space(page),
        "version": {
            "number": (page.get("version") or {}).get("number"),
            # version.when maps to frontmatter source.source_updated
            "when": (page.get("version") or {}).get("when"),
            "by": ((page.get("version") or {}).get("by") or {}).get("displayName"),
        },
        "url": (page.get("_links") or {}).get("webui"),
        "exported_with": "export_confluence.py",
    }
    base.with_suffix(".json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"saved {base}.html / .json (version.when={meta['version']['when']})")


def fetch_page(base_url, auth_header, page_id, fatal=True):
    return api_get(base_url, auth_header, f"/rest/api/content/{page_id}",
                   {"expand": PAGE_FIELDS}, fatal=fatal)


def fetch_children(base_url, auth_header, page_id):
    """Yield direct child pages, following pagination."""
    start = 0
    while True:
        data = api_get(base_url, auth_header, f"/rest/api/content/{page_id}/child/page", {
            "expand": PAGE_FIELDS,
            "limit": 50,
            "start": start,
        })
        results = data.get("results", [])
        yield from results
        if len(results) < data.get("limit", 50):
            return
        start += len(results)


def fetch_subtree(base_url, auth_header, root_id):
    """Yield the root page and every descendant (BFS over the page tree)."""
    queue = [fetch_page(base_url, auth_header, root_id)]
    while queue:
        page = queue.pop(0)
        yield page
        queue.extend(fetch_children(base_url, auth_header, page["id"]))


def fetch_space_pages(base_url, auth_header, space_key):
    """Yield all pages of a space, following pagination."""
    start = 0
    while True:
        data = api_get(base_url, auth_header, "/rest/api/content", {
            "spaceKey": space_key,
            "type": "page",
            "expand": PAGE_FIELDS,
            "limit": 50,
            "start": start,
        })
        results = data.get("results", [])
        yield from results
        if len(results) < data.get("limit", 50):
            return
        start += len(results)


def extract_links(body_html):
    """Return (page ids, page titles) referenced by links in a page body."""
    ids = set(LINK_ID_RE.findall(body_html))
    titles = {html.unescape(t) for t in LINK_TITLE_RE.findall(body_html)}
    return ids, titles


def resolve_title(base_url, auth_header, space_key, title):
    """Resolve an internal link stored by title to a page (same space only)."""
    data = api_get(base_url, auth_header, "/rest/api/content", {
        "spaceKey": space_key,
        "title": title,
        "type": "page",
        "expand": PAGE_FIELDS,
        "limit": 1,
    }, fatal=False)
    results = (data or {}).get("results", [])
    return results[0] if results else None


def follow_links(base_url, auth_header, exported, out_dir):
    """Export pages linked from already-exported bodies (depth 1, same space)."""
    allowed_spaces = {page_space(p) for p in exported.values()}
    followed = []
    for page in list(exported.values()):  # snapshot: links found in followed pages are NOT followed further
        ids, titles = extract_links(page_body(page))
        candidates = []
        for pid in ids:
            if pid not in exported:
                linked = fetch_page(base_url, auth_header, pid, fatal=False)
                if linked:
                    candidates.append(linked)
        for title in titles:
            linked = resolve_title(base_url, auth_header, page_space(page), title)
            if linked:
                candidates.append(linked)
        for linked in candidates:
            if linked["id"] in exported:
                continue
            if page_space(linked) not in allowed_spaces:
                print(f"skip {linked['id']} ({linked.get('title')}): "
                      f"outside space(s) {sorted(s for s in allowed_spaces if s)}")
                continue
            save_page(linked, out_dir)
            exported[linked["id"]] = linked
            followed.append(linked)
    return followed


def resolve_out_dir(args, kb_root: Path) -> Path:
    if args.project and args.out:
        sys.exit("--project and --out are mutually exclusive")
    if args.project:
        if not (kb_root / "projects" / args.project).is_dir():
            projects_dir = kb_root / "projects"
            existing = sorted(p.name for p in projects_dir.iterdir()
                              if p.is_dir()) if projects_dir.is_dir() else []
            sys.exit(f"unknown project '{args.project}': projects/{args.project}/ does not exist.\n"
                     f"Run the repo excavation first (PROMPTS.md #1). Existing projects: {existing}")
        return kb_root / "_imports" / "raw" / args.project
    if args.out:
        return Path(args.out)
    return kb_root / "_imports" / "raw" / "confluence"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--page-ids", nargs="+", help="explicit page IDs to export")
    group.add_argument("--parent-page-id", help="export this page and all its descendants")
    group.add_argument("--space-key", help="export every page in this space")
    parser.add_argument("--project", default=None,
                        help="save into _imports/raw/<slug>/ (slug must exist under projects/)")
    parser.add_argument("--follow-links", action="store_true",
                        help="also export pages linked from exported bodies (depth 1, same space)")
    parser.add_argument("--out", default=None,
                        help="explicit output dir (default: _imports/raw/confluence)")
    args = parser.parse_args()

    kb_root = Path(__file__).resolve().parent.parent
    out_dir = resolve_out_dir(args, kb_root)

    base_url = get_env("CONFLUENCE_BASE_URL")
    email = get_env("CONFLUENCE_EMAIL")
    token = get_env("CONFLUENCE_API_TOKEN")
    auth_header = "Basic " + base64.b64encode(f"{email}:{token}".encode()).decode()

    out_dir.mkdir(parents=True, exist_ok=True)

    exported = {}  # page id -> page (dedup across modes and link following)

    def export(page):
        if page["id"] not in exported:
            save_page(page, out_dir)
            exported[page["id"]] = page

    if args.page_ids:
        # non-fatal: one unreachable/forbidden page must not discard the others
        failed = []
        for page_id in args.page_ids:
            page = fetch_page(base_url, auth_header, page_id, fatal=False)
            if page is None:
                failed.append(page_id)
                continue
            export(page)
        if failed:
            print(f"failed page id(s): {failed}")
    elif args.parent_page_id:
        for page in fetch_subtree(base_url, auth_header, args.parent_page_id):
            export(page)
    else:
        for page in fetch_space_pages(base_url, auth_header, args.space_key):
            export(page)

    n_primary = len(exported)
    followed = follow_links(base_url, auth_header, exported, out_dir) if args.follow_links else []

    print(f"\ndone: {n_primary} page(s) exported to {out_dir}")
    if args.follow_links:
        print(f"followed {len(followed)} linked page(s)" + (" — review this list:" if followed else ""))
        for p in followed:
            print(f"  {p['id']}  {p.get('title')}")


if __name__ == "__main__":
    main()

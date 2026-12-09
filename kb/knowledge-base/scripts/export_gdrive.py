#!/usr/bin/env python3
"""Export Google Docs / Sheets / Slides to _imports/raw/gdrive/.

Export formats follow the import pipeline (blueprint 6.1):
  - Google Docs   -> Markdown (.md)            [Drive files.export, native md]
  - Google Sheets -> .xlsx (formatting = source of truth) + .csv per tab
  - Google Slides -> .pdf (keeps 2D layout + images)

Credential via environment variable (never hardcoded):
  GDRIVE_ACCESS_TOKEN  OAuth2 access token with scope
                       https://www.googleapis.com/auth/drive.readonly
                       (+ spreadsheets.readonly for per-tab CSV export)

  Quick way to obtain one with gcloud:
    gcloud auth login --enable-gdrive-access
    export GDRIVE_ACCESS_TOKEN="$(gcloud auth print-access-token)"

Usage:
  python3 scripts/export_gdrive.py --file-ids <id1> <id2> ...
  python3 scripts/export_gdrive.py --file-ids <id> --out _imports/raw/gdrive

Stdlib only (urllib) — no extra dependencies.
"""

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

DRIVE_API = "https://www.googleapis.com/drive/v3"
SHEETS_API = "https://sheets.googleapis.com/v4"

MIME_DOC = "application/vnd.google-apps.document"
MIME_SHEET = "application/vnd.google-apps.spreadsheet"
MIME_SLIDES = "application/vnd.google-apps.presentation"

EXPORT_PLAN = {
    MIME_DOC: [("text/markdown", ".md")],
    MIME_SHEET: [("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx")],
    MIME_SLIDES: [("application/pdf", ".pdf")],
}


def get_token():
    token = os.environ.get("GDRIVE_ACCESS_TOKEN")
    if not token:
        sys.exit("missing environment variable GDRIVE_ACCESS_TOKEN (see script docstring)")
    return token


def http_get(url, token, params=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code} on {url}: {e.read().decode('utf-8', 'replace')[:500]}")


def slugify(name):
    slug = re.sub(r"[^\w\s-]", "", name, flags=re.UNICODE).strip().lower()
    slug = re.sub(r"[\s_]+", "-", slug)
    return slug[:60] or "untitled"


def export_file(file_id, token, out_dir: Path):
    meta = json.loads(http_get(f"{DRIVE_API}/files/{file_id}", token, {
        "fields": "id,name,mimeType,modifiedTime,webViewLink",
    }))
    mime = meta["mimeType"]
    slug = slugify(meta["name"])
    base = out_dir / f"{file_id}-{slug}"

    if mime not in EXPORT_PLAN:
        print(f"skip {meta['name']}: unsupported mimeType {mime} "
              "(plain files: download manually or extend EXPORT_PLAN)")
        return

    for export_mime, ext in EXPORT_PLAN[mime]:
        data = http_get(f"{DRIVE_API}/files/{file_id}/export", token, {"mimeType": export_mime})
        base.with_suffix(ext).write_bytes(data)
        print(f"saved {base}{ext}")

    if mime == MIME_SHEET:
        export_sheet_tabs_csv(file_id, slug, token, out_dir)

    sidecar = {
        "id": meta["id"],
        "name": meta["name"],
        "mimeType": mime,
        # modifiedTime maps to frontmatter source.source_updated
        "modifiedTime": meta.get("modifiedTime"),
        "url": meta.get("webViewLink"),
        "exported_with": "export_gdrive.py",
    }
    base.with_suffix(".json").write_text(
        json.dumps(sidecar, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"saved {base}.json (modifiedTime={sidecar['modifiedTime']})")


def export_sheet_tabs_csv(file_id, slug, token, out_dir: Path):
    """One CSV per tab. CSV loses colors/formatting — the .xlsx stays the raw source."""
    meta = json.loads(http_get(f"{SHEETS_API}/spreadsheets/{file_id}", token, {
        "fields": "sheets.properties(sheetId,title)",
    }))
    for sheet in meta.get("sheets", []):
        props = sheet["properties"]
        gid, title = props["sheetId"], slugify(props["title"])
        # The Drive export API has no per-tab CSV, so use the documented export URL.
        url = (f"https://docs.google.com/spreadsheets/d/{file_id}/export"
               f"?format=csv&gid={gid}")
        data = http_get(url, token)
        csv_path = out_dir / f"{file_id}-{slug}--{title}.csv"
        csv_path.write_bytes(data)
        print(f"saved {csv_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file-ids", nargs="+", required=True,
                        help="Drive file IDs (from the document URL)")
    parser.add_argument("--out", default=None,
                        help="output dir (default: <kb-root>/_imports/raw/gdrive)")
    args = parser.parse_args()

    token = get_token()
    kb_root = Path(__file__).resolve().parent.parent
    out_dir = Path(args.out) if args.out else kb_root / "_imports" / "raw" / "gdrive"
    out_dir.mkdir(parents=True, exist_ok=True)

    for file_id in args.file_ids:
        export_file(file_id, token, out_dir)


if __name__ == "__main__":
    main()

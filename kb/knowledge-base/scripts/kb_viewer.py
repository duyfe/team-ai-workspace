#!/usr/bin/env python3
"""Serve the KB Graph viewer locally and open it in the browser.

  python3 knowledge-base/scripts/kb_viewer.py [--port 8765] [--no-open]

Static files only (viewer/ + index/graph/*.json), bound to 127.0.0.1. The viewer reads the same partitions the MCP
server uses, so run scripts/kb_refresh.py first if the graph may be stale.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import threading
import webbrowser
from pathlib import Path

KB = Path(__file__).resolve().parent.parent


class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:  # only expose what the viewer needs
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean in ("/", "/viewer", "/viewer/"):
            return str(KB / "viewer" / "index.html")
        if clean.startswith("/viewer/") or clean.startswith("/index/graph/"):
            return str(KB / clean.lstrip("/"))
        return str(KB / "viewer" / "__forbidden__")

    def log_message(self, fmt, *args):  # quiet
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    if not (KB / "index" / "graph" / "_global.json").is_file():
        print("index/graph/_global.json missing — run scripts/kb_refresh.py first")
        return 1
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), functools.partial(Handler, directory=str(KB)))
    url = f"http://127.0.0.1:{args.port}/viewer/"
    print(f"KB Graph viewer: {url}  (Ctrl+C to stop)")
    if not args.no_open:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())

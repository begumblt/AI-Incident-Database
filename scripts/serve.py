#!/usr/bin/env python3
"""Serve docs/ under the GitHub Pages project subpath, like production.

    python3 scripts/serve.py [--port 8000] [--dir docs]
    -> http://localhost:8000/AI-Incident-Database/

Requests outside the subpath return 404, so root-absolute links show up as broken.
"""
from __future__ import annotations

import argparse
import functools
import http.server
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREFIX = "/AI-Incident-Database"


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", ""):
            self.send_response(302)
            self.send_header("Location", PREFIX + "/")
            self.end_headers()
            return
        if self.path == PREFIX:
            self.send_response(301)
            self.send_header("Location", PREFIX + "/")
            self.end_headers()
            return
        if not self.path.startswith(PREFIX + "/"):
            self.send_error(404, "Outside project subpath")
            return
        self.path = self.path[len(PREFIX):]
        super().do_GET()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--dir", default="docs", help="built site to serve (default: docs)")
    args = ap.parse_args()
    serve(ROOT / args.dir, args.port, args.bind)


def serve(directory: Path, port: int = 8000, bind: str = "127.0.0.1") -> None:
    handler = functools.partial(Handler, directory=str(directory))
    with http.server.ThreadingHTTPServer((bind, port), handler) as srv:
        print(f"Serving {directory.name}/ at http://{bind}:{port}{PREFIX}/  (Ctrl+C to stop)")
        srv.serve_forever()


if __name__ == "__main__":
    main()

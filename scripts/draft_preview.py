#!/usr/bin/env python3
"""Preview build: every record, drafts included, into preview/ (git-ignored).

Usage:
    python3 scripts/draft_preview.py               # build, check, serve on :8000
    python3 scripts/draft_preview.py --no-serve    # build and check only
    python3 scripts/draft_preview.py --port 8001

docs/ is never touched, so drafts cannot reach GitHub Pages by accident.
For the release build use scripts/build.py.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
import check_site  # noqa: E402
import serve  # noqa: E402

PREVIEW_DIR = build.ROOT / "preview"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-serve", action="store_true", help="build and check, then exit")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()

    build.build(PREVIEW_DIR, include_drafts=True)
    status = check_site.check(PREVIEW_DIR)
    if args.no_serve:
        sys.exit(status)
    try:
        serve.serve(PREVIEW_DIR, args.port)
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()

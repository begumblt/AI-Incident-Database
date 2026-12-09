#!/usr/bin/env python3
"""Local preview of the site as it would be released: reviewed records only.

Usage:
    python3 scripts/preview.py              # build -> preview/published/, serve, watch
    python3 scripts/preview.py --no-watch   # build and serve, no rebuilds
    python3 scripts/preview.py --no-serve   # build and check once, then exit
    python3 scripts/preview.py --port 8005  # fixed port (default: first free from 8000)

Watching rebuilds on every change in content/, scripts/ or assets/ and reloads open
pages; a failed rebuild shows its errors in a banner and keeps the last good build.
docs/ is never touched: the release build is scripts/build.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from preview_server import run_preview  # noqa: E402

if __name__ == "__main__":
    run_preview("published", __doc__)

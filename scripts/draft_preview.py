#!/usr/bin/env python3
"""Local preview with drafts: reviewed records and drafts.

Usage:
    python3 scripts/draft_preview.py              # build -> preview/drafts/, serve, watch
    python3 scripts/draft_preview.py --no-watch   # build and serve, no rebuilds
    python3 scripts/draft_preview.py --no-serve   # build and check once (same as draft_build.py)
    python3 scripts/draft_preview.py --port 8005  # fixed port (default: first free from 8000)

Watching rebuilds on every change in content/, scripts/ or assets/ and reloads open
pages; a failed rebuild shows its errors in a banner and keeps the last good build.
Drafts never reach docs/: the release build is scripts/build.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from preview_server import run_preview  # noqa: E402

if __name__ == "__main__":
    run_preview("drafts", __doc__)

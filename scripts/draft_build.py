#!/usr/bin/env python3
"""Build every record, reviewed and drafts, into preview/drafts/ and check it.

Usage:
    python3 scripts/draft_build.py

Builds once, runs check_site and exits non-zero on errors; no server. The folder
is replaced only if the build and check pass. To serve and watch it, use
scripts/draft_preview.py. Drafts never reach docs/: the release build is scripts/build.py.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from preview_server import build_and_check  # noqa: E402

if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    sys.exit(build_and_check("drafts"))

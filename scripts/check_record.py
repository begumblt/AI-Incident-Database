#!/usr/bin/env python3
"""Validate records without building: errors and warnings for each file given.

Usage:
    python3 scripts/check_record.py content/incidents/<slug>.json [...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import validate  # noqa: E402


def main() -> None:
    failed = False
    for name in sys.argv[1:]:
        path = Path(name)
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR {name}: {exc}")
            failed = True
            continue
        errors, warnings = validate(record, path)
        for w in warnings:
            print(f"warn  {name}: {w}")
        for err in errors:
            print(f"ERROR {name}: {err}")
        failed = failed or bool(errors)
        print(f"{name}: {len(errors)} error(s), {len(warnings)} warning(s)")
    sys.exit(1 if failed or len(sys.argv) < 2 else 0)


if __name__ == "__main__":
    main()

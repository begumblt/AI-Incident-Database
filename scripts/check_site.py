#!/usr/bin/env python3
"""Check the built site in docs/: local links, anchors, case pages, count.

Usage:
    python3 scripts/check_site.py               # check whatever is built
    python3 scripts/check_site.py --expect 10   # also require exactly 10 case pages
    python3 scripts/check_site.py --dir preview/drafts  # check the draft preview instead
"""
from __future__ import annotations

import argparse
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs"  # replaced by --dir
REQUIRED_IDS = ("general", "technical", "research", "governance")


class PageScan(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.refs: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.append(a["id"])
        for key in ("href", "src"):
            if a.get(key) is not None:
                self.refs.append(a[key])


def scan(path: Path, cache: dict[Path, PageScan]) -> PageScan:
    if path not in cache:
        p = PageScan()
        p.feed(path.read_text(encoding="utf-8"))
        cache[path] = p
    return cache[path]


def resolve(page: Path, ref: str) -> tuple[Path, str] | None:
    """Map a local href/src to (file, fragment); None for external links."""
    parts = urlsplit(ref)
    if parts.scheme or parts.netloc or ref.startswith("//"):
        return None
    if parts.path.startswith("/"):
        raise ValueError("root-absolute link breaks under the project subpath")
    target = page if not parts.path else (page.parent / unquote(parts.path))
    if parts.path.endswith("/") or (target.exists() and target.is_dir()):
        target = target / "index.html"
    return target.resolve(), parts.fragment


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--expect", type=int, help="required number of case pages")
    ap.add_argument("--dir", default="docs", help="built site to check (default: docs)")
    args = ap.parse_args()
    sys.exit(check(ROOT / args.dir, args.expect))


def check(out_dir: Path, expect: int | None = None) -> int:
    """Check a built site; print problems and return an exit code."""
    global OUT_DIR
    OUT_DIR = out_dir
    if not (OUT_DIR / "index.html").exists():
        print(f"{OUT_DIR.name}/index.html missing: build first", file=sys.stderr)
        return 1

    errors: list[str] = []
    cache: dict[Path, PageScan] = {}
    pages = sorted(OUT_DIR.rglob("*.html"))
    cases = sorted(OUT_DIR.glob("cases/*/index.html"))

    for page in pages:
        rel = page.relative_to(ROOT)
        p = scan(page, cache)
        dupes = {i for i in p.ids if p.ids.count(i) > 1}
        if dupes:
            errors.append(f"{rel}: duplicate id(s) {sorted(dupes)}")
        for ref in p.refs:
            if ref.startswith(("mailto:", "tel:", "javascript:")):
                continue
            try:
                hit = resolve(page, ref)
            except ValueError as exc:
                errors.append(f"{rel}: {ref!r}: {exc}")
                continue
            if hit is None:
                continue
            target, frag = hit
            if OUT_DIR.resolve() not in target.parents:
                errors.append(f"{rel}: {ref!r} points outside {OUT_DIR.name}/")
            elif not target.exists():
                errors.append(f"{rel}: broken link {ref!r}")
            elif frag and target.suffix == ".html" and frag not in scan(target, cache).ids:
                errors.append(f"{rel}: missing anchor {ref!r}")

    for page in cases:
        rel = page.relative_to(ROOT)
        p = scan(page, cache)
        missing = [i for i in REQUIRED_IDS if i not in p.ids]
        if missing:
            errors.append(f"{rel}: missing section id(s) {missing}")
        if not any(r.rstrip("/").endswith("impressum") or "impressum/" in r for r in p.refs):
            errors.append(f"{rel}: no link to the Impressum")

    home = scan(OUT_DIR / "index.html", cache)
    linked = {r for r in home.refs if r.startswith("cases/")}
    for page in cases:
        href = f"cases/{page.parent.name}/"
        if href not in linked:
            errors.append(f"{OUT_DIR.name}/index.html: no timeline card for {href}")

    if expect is not None and len(cases) != expect:
        errors.append(f"expected {expect} case pages, found {len(cases)}")

    for err in errors:
        print(f"ERROR {err}", file=sys.stderr)
    print(f"Checked {len(pages)} page(s), {len(cases)} case page(s): "
          f"{'OK' if not errors else f'{len(errors)} problem(s)'}")
    return 1 if errors else 0


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build the static site in docs/ from content/incidents/*.json.

Usage:
    python3 scripts/build.py         # release build: accepted records only -> docs/
    python3 scripts/draft_preview.py   # preview incl. drafts -> preview/ (not committed)

See SCHEMA.md for the record format and the render_case contract.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content" / "incidents"
SITE_CONFIG = ROOT / "content" / "site.json"
ASSETS_DIR = ROOT / "assets"
OUT_DIR = ROOT / "docs"
KEEP_IN_OUT = {"CNAME"}  # files in docs/ that survive a rebuild

SECTION_IDS = ("general", "technical", "research", "governance")
STATUSES = ("draft", "in-review", "accepted")
RELATIONS = ("direct follow-up", "related")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SORT_RE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")
PLACEHOLDER_URL = "TODO"


def e(value: object) -> str:
    """Escape any user-visible value for HTML text or attribute context."""
    return html.escape(str(value), quote=True)


# --------------------------------------------------------------------------
# Loading and validation
# --------------------------------------------------------------------------

def sort_key(sort_date: str) -> tuple[int, int, int]:
    """'2025' -> (2025, 0, 0); '2025-07' -> (2025, 7, 0); '2025-07-11' -> (2025, 7, 11).

    Missing month/day sort as 0, so an approximate date comes after the exact
    dates in the same period on a newest-first timeline.
    """
    m = SORT_RE.match(sort_date)
    if not m:
        raise ValueError(f"bad sortDate {sort_date!r}")
    y, mo, d = (int(g) if g else 0 for g in m.groups())
    if mo and not 1 <= mo <= 12 or d and not 1 <= d <= 31:
        raise ValueError(f"bad sortDate {sort_date!r}")
    return (y, mo, d)


def _check_text(errors: list[str], where: str, value: object, one_line=False) -> None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{where}: must be a non-empty string")
    elif one_line and ("\n" in value or "\r" in value):
        errors.append(f"{where}: must be a single line")


def _check_paragraph(errors, warnings, where, para, source_ids, research=False):
    if not isinstance(para, dict):
        errors.append(f"{where}: must be an object")
        return
    allowed = {"text", "sourceIds"} | ({"relation"} if research else set())
    extra = set(para) - allowed
    if extra:
        errors.append(f"{where}: unknown field(s) {sorted(extra)}")
    _check_text(errors, f"{where}.text", para.get("text"))
    ids = para.get("sourceIds")
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        errors.append(f"{where}.sourceIds: must be a list of strings")
    else:
        if not ids:
            warnings.append(f"{where}: no sourceIds (fine only for editorial text)")
        for sid in ids:
            if sid not in source_ids:
                errors.append(f"{where}.sourceIds: unknown source id {sid!r}")
    if research and para.get("relation") not in RELATIONS:
        errors.append(f"{where}.relation: must be one of {RELATIONS}")


def validate(record: dict, path: Path) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for one record."""
    errors: list[str] = []
    warnings: list[str] = []

    slug = record.get("slug")
    if not isinstance(slug, str) or not SLUG_RE.match(slug):
        errors.append("slug: must match [a-z0-9-]+")
    elif slug != path.stem:
        errors.append(f"slug {slug!r} does not match file name {path.name!r}")

    for f in ("title", "date", "researchField"):
        _check_text(errors, f, record.get(f), one_line=True)
    _check_text(errors, "summary", record.get("summary"), one_line=True)
    if "dateNote" in record:
        _check_text(errors, "dateNote", record["dateNote"], one_line=True)

    try:
        sort_key(record.get("sortDate", ""))
    except (ValueError, TypeError):
        errors.append("sortDate: must be YYYY, YYYY-MM or YYYY-MM-DD")

    status = record.get("status")
    if status not in STATUSES:
        errors.append(f"status: must be one of {STATUSES}")

    # Sources
    source_ids: set[str] = set()
    sources = record.get("sources")
    if not isinstance(sources, list) or not sources:
        errors.append("sources: must be a non-empty list")
        sources = []
    for i, src in enumerate(sources):
        where = f"sources[{i}]"
        if not isinstance(src, dict):
            errors.append(f"{where}: must be an object")
            continue
        sid = src.get("id")
        if not isinstance(sid, str) or not SLUG_RE.match(sid):
            errors.append(f"{where}.id: must match [a-z0-9-]+")
        elif sid in source_ids:
            errors.append(f"{where}.id: duplicate {sid!r}")
        else:
            source_ids.add(sid)
        _check_text(errors, f"{where}.title", src.get("title"), one_line=True)
        url = src.get("url")
        if url == PLACEHOLDER_URL:
            msg = f"{where}.url: placeholder {PLACEHOLDER_URL!r}"
            (errors if status == "accepted" else warnings).append(msg)
        elif not isinstance(url, str) or not re.match(r"^https?://\S+$", url):
            errors.append(f"{where}.url: must be an http(s) URL")

    # Sections
    sections = record.get("sections")
    if not isinstance(sections, dict) or set(sections) != set(SECTION_IDS):
        errors.append(f"sections: must have exactly the keys {SECTION_IDS}")
        sections = {}
    for sec in SECTION_IDS:
        items = sections.get(sec, [])
        if not isinstance(items, list) or not items:
            errors.append(f"sections.{sec}: must be a non-empty list")
            continue
        for i, para in enumerate(items):
            _check_paragraph(errors, warnings, f"sections.{sec}[{i}]", para,
                             source_ids, research=(sec == "research"))

    if "action" not in record:
        errors.append("action: required (plain-language action shown in General)")
    else:
        _check_paragraph(errors, warnings, "action", record["action"], source_ids)

    # Unused sources are allowed but worth a look.
    cited = {sid for sec in sections.values() if isinstance(sec, list)
             for p in sec if isinstance(p, dict)
             for sid in (p.get("sourceIds") or [])}
    if isinstance(record.get("action"), dict):
        cited |= set(record["action"].get("sourceIds") or [])
    for sid in sorted(source_ids - cited):
        warnings.append(f"source {sid!r} is never cited")

    return errors, warnings


def load_records(include_drafts: bool) -> list[dict]:
    files = sorted(CONTENT_DIR.glob("*.json"))
    published: list[dict] = []
    seen: dict[str, Path] = {}
    failed = False
    skipped: list[str] = []

    for path in files:
        rel = path.relative_to(ROOT)
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR {rel}: {exc}", file=sys.stderr)
            failed = True
            continue
        if not isinstance(record, dict):
            print(f"ERROR {rel}: top level must be an object", file=sys.stderr)
            failed = True
            continue

        errors, warnings = validate(record, path)
        slug = record.get("slug")
        if isinstance(slug, str):
            if slug in seen:
                errors.append(f"duplicate slug {slug!r} (also in {seen[slug].name})")
            seen[slug] = path

        publish = record.get("status") == "accepted" or include_drafts
        for w in warnings:
            print(f"warn  {rel}: {w}", file=sys.stderr)
        for err in errors:
            level = "ERROR" if publish else "warn "
            print(f"{level} {rel}: {err}{'' if publish else ' (not published)'}",
                  file=sys.stderr)
        if errors and publish:
            failed = True
        elif publish and not errors:
            published.append(record)
        elif not publish:
            skipped.append(f"{path.stem} ({record.get('status')})")

    if failed:
        sys.exit("Build failed: fix the errors above.")
    if skipped:
        print(f"Skipped {len(skipped)} unpublished record(s): {', '.join(skipped)}\n"
              "      Run scripts/draft_preview.py to preview them.", file=sys.stderr)
    published.sort(key=lambda r: (sort_key(r["sortDate"]), r["slug"]), reverse=True)
    return published


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

def load_site_config() -> dict:
    if SITE_CONFIG.exists():
        return json.loads(SITE_CONFIG.read_text(encoding="utf-8"))
    return {}


def footer(prefix: str) -> str:
    return (f'<footer class="site-footer"><a href="{prefix}impressum/">Impressum</a>'
            f' · <a href="{prefix}">All incidents</a></footer>')


def page(title: str, body: str, prefix: str, styles: list[str], scripts: list[str]) -> str:
    links = "".join(f'<link rel="stylesheet" href="{prefix}assets/{e(s)}">' for s in styles)
    js = "".join(f'<script src="{prefix}assets/{e(s)}" defer></script>' for s in scripts)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
{links}{js}
</head>
<body>
{body}
{footer(prefix)}
</body>
</html>
"""


def optional_assets(*names: str) -> list[str]:
    return [n for n in names if (ASSETS_DIR / n).exists()]


def render_timeline(records: list[dict], site: dict) -> str:
    title = site.get("siteTitle", "AI Incident Database")
    groups: list[tuple[int, list[dict]]] = []
    for r in records:
        year = sort_key(r["sortDate"])[0]
        if not groups or groups[-1][0] != year:
            groups.append((year, []))
        groups[-1][1].append(r)

    parts = [f'<header class="site-header" data-theme="dark"><h1>{e(title)}</h1>'
             f'<p class="lede">{e(site.get("tagline", "Documented AI incidents, newest first."))}</p>'
             f'</header>', '<main class="timeline">']
    if not records:
        parts.append('<p class="empty">No reviewed records yet.</p>')
    for year, items in groups:
        parts.append(f'<section class="year" aria-labelledby="y{year}">'
                     f'<h2 id="y{year}">{year}</h2><ol class="cards">')
        for r in items:
            draft = "" if r["status"] == "accepted" else \
                f'<span class="card-status">{e(r["status"])}</span>'
            parts.append(
                f'<li><a class="card" href="cases/{e(r["slug"])}/">'
                f'<time class="card-date" datetime="{e(r["sortDate"])}">{e(r["date"])}</time>'
                f'<span class="card-title">{e(r["title"])}</span>'
                f'<span class="card-summary">{e(r["summary"])}</span>'
                f'<span class="card-field">Research: {e(r["researchField"])}</span>'
                f'{draft}</a></li>')
        parts.append("</ol></section>")
    parts.append("</main>")
    return page(title, "\n".join(parts), "",
                ["timeline.css"] + optional_assets("case.css"),
                optional_assets("nav.js"))


def render_impressum(site: dict) -> str:
    pub = site.get("publisher")
    if pub:
        lines = [pub.get("name", "")] + list(pub.get("address", []))
        body = "<br>".join(e(l) for l in lines if l)
        if pub.get("email"):
            body += f'<br><a href="mailto:{e(pub["email"])}">{e(pub["email"])}</a>'
    else:
        body = "Publisher details are pending team sign-off."
    return page("Impressum", f'<main class="impressum"><h1>Impressum</h1><p>{body}</p></main>',
                "../", ["timeline.css"] + optional_assets("case.css"), [])


SECTION_TITLES = {
    "general": "General overview",
    "technical": "Technical impact",
    "research": "Current technical research",
    "governance": "Advocacy & governance",
}


def _fallback_render_case(record: dict) -> str:
    """Minimal case page used until scripts/case_page.py (Nicola) lands."""
    src_index = {s["id"]: n for n, s in enumerate(record["sources"], 1)}

    def cites(ids: list[str]) -> str:
        return "".join(f' <a class="cite" href="#src-{e(i)}">[{src_index[i]}]</a>' for i in ids)

    def para(p: dict, extra: str = "") -> str:
        rel = f'<span class="relation">{e(p["relation"])}</span> ' if "relation" in p else ""
        return f'<p>{rel}{e(p["text"])}{cites(p["sourceIds"])}{extra}</p>'

    out = ['<nav class="crumbs"><a href="../../">← All incidents</a></nav>',
           '<main class="case"><header>',
           f'<p class="case-date">{e(record["date"])}</p>',
           f'<h1>{e(record["title"])}</h1>']
    if record.get("dateNote"):
        out.append(f'<p class="date-note">{e(record["dateNote"])}</p>')
    out.append('<nav class="toc">' + " · ".join(
        f'<a href="#{s}">{e(SECTION_TITLES[s])}</a>' for s in SECTION_IDS) + "</nav></header>")
    for sec in SECTION_IDS:
        out.append(f'<section id="{sec}"><h2>{e(SECTION_TITLES[sec])}</h2>')
        out.extend(para(p) for p in record["sections"][sec])
        if sec == "general":
            act = record["action"]
            out.append(f'<p class="action"><strong>What you can do:</strong> {e(act["text"])}'
                       f'{cites(act["sourceIds"])} <a href="#governance">See governance →</a></p>')
        out.append("</section>")
    out.append('<section id="sources"><h2>Sources</h2><ol>')
    for s in record["sources"]:
        url = s["url"]
        link = (f'<a href="{e(url)}" rel="noopener">{e(s["title"])}</a>'
                if url != PLACEHOLDER_URL else f'{e(s["title"])} <em>(URL pending)</em>')
        out.append(f'<li id="src-{e(s["id"])}">{link}</li>')
    out.append("</ol></section></main>")
    return page(record["title"], "\n".join(out), "../../",
                ["timeline.css"] + optional_assets("case.css"), optional_assets("nav.js"))


def get_case_renderer():
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        from case_page import render_case  # type: ignore[import-not-found]
    except ModuleNotFoundError as exc:
        if exc.name != "case_page":
            raise
        print("note  scripts/case_page.py not found; using fallback case renderer",
              file=sys.stderr)
        return _fallback_render_case
    return render_case


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

def clean_output(out_dir: Path) -> None:
    out_dir.mkdir(exist_ok=True)
    for child in out_dir.iterdir():
        if child.name in KEEP_IN_OUT:
            continue
        shutil.rmtree(child) if child.is_dir() else child.unlink()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(out_dir: Path = OUT_DIR, include_drafts: bool = False) -> None:
    records = load_records(include_drafts)
    site = load_site_config()
    render_case = get_case_renderer()

    clean_output(out_dir)
    if ASSETS_DIR.is_dir():
        shutil.copytree(ASSETS_DIR, out_dir / "assets")
    (out_dir / ".nojekyll").touch()
    write(out_dir / "index.html", render_timeline(records, site))
    write(out_dir / "impressum" / "index.html", render_impressum(site))
    for r in records:
        write(out_dir / "cases" / r["slug"] / "index.html", render_case(r))

    if not site.get("publisher"):
        print("warn  content/site.json: publisher details missing (Impressum is a placeholder)",
              file=sys.stderr)
    drafts = sum(r["status"] != "accepted" for r in records)
    print(f"Built {len(records)} case page(s) into {out_dir.relative_to(ROOT)}/"
          + (f" ({drafts} not accepted, preview only)" if drafts else ""))


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    build()


if __name__ == "__main__":
    main()

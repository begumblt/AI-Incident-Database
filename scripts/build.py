#!/usr/bin/env python3
"""Build the static site in docs/ from content/incidents/*.json.

Usage:
    python3 scripts/build.py           # release build: reviewed records only -> docs/
    python3 scripts/preview.py         # local preview, reviewed only -> preview/published/
    python3 scripts/draft_preview.py   # local preview incl. drafts -> preview/drafts/
    python3 scripts/draft_build.py     # build incl. drafts -> preview/drafts/, no server

See SCHEMA.md for the record format and the render_case contract.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from incident_timeline import (  # noqa: E402
    STYLESHEET as TIMELINE_CSS, render_incident_timeline, validate_timeline)
from text_marks import count_todos, text as tx  # noqa: E402  (escape + mark TODO)

ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content" / "incidents"
SITE_CONFIG = ROOT / "content" / "site.json"
ASSETS_DIR = ROOT / "assets"
OUT_DIR = ROOT / "docs"
KEEP_IN_OUT = {"CNAME"}  # files in docs/ that survive a rebuild

# Agreed schema (project page, "Shared implementation agreement").
SECTION_IDS = ("general", "technical", "research", "governance")  # fragment IDs
PARAGRAPH_LISTS = ("lead", "general", "uncertainty", "technical", "research", "governance")
REQUIRED_NONEMPTY = ("general", "technical", "research", "governance")
OPTIONAL_WARNINGS = {  # warning when an optional paragraph list is missing or empty
    "lead": "lead: missing (summary is shown instead; write a longer cited opening)",
    "uncertainty": "uncertainty: empty (say what is still uncertain)",
}
KNOWN_FIELDS = {
    "slug", "title", "displayDate", "sortDate", "dateBasis", "fields", "summary",
    *PARAGRAPH_LISTS, "timeline", "sources", "reviewedOn", "status",
}
PUBLISHED_STATUS = "reviewed"
STATUSES = ("draft", PUBLISHED_STATUS)
RELATIONS = {"direct": "Direct follow-up", "related": "Related research"}
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SORT_RE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")
DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PLACEHOLDER = "TODO"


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


class Problems:
    """Collects errors and warnings. Unfinished work (TODO) is an error only once reviewed."""

    def __init__(self, reviewed: bool) -> None:
        self.reviewed = reviewed
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def unfinished(self, msg: str) -> None:
        (self.errors if self.reviewed else self.warnings).append(msg)


def _check_text(p: Problems, where: str, value: object, one_line=False) -> None:
    if not isinstance(value, str) or not value.strip():
        p.errors.append(f"{where}: must be a non-empty string")
        return
    if one_line and ("\n" in value or "\r" in value):
        p.errors.append(f"{where}: must be a single line")
    if PLACEHOLDER in value:
        p.unfinished(f"{where}: contains {PLACEHOLDER}")


def _check_paragraph(p: Problems, where: str, para: object, source_ids: set[str],
                     research: bool) -> None:
    if not isinstance(para, dict):
        p.errors.append(f"{where}: must be an object")
        return
    allowed = {"text", "sourceIds"} | ({"relation"} if research else set())
    extra = set(para) - allowed
    if extra:
        p.errors.append(f"{where}: unknown field(s) {sorted(extra)}")
    _check_text(p, f"{where}.text", para.get("text"))
    ids = para.get("sourceIds")
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        p.errors.append(f"{where}.sourceIds: must be a list of strings")
    else:
        for sid in ids:
            if sid not in source_ids:
                p.errors.append(f"{where}.sourceIds: unknown source id {sid!r}")
    if research and para.get("relation") not in RELATIONS:
        p.errors.append(f"{where}.relation: must be one of {sorted(RELATIONS)}")


def validate(record: dict, path: Path) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for one record."""
    status = record.get("status")
    p = Problems(reviewed=status == PUBLISHED_STATUS)

    unknown = set(record) - KNOWN_FIELDS
    if unknown:
        p.warnings.append(f"unknown top-level field(s) {sorted(unknown)} (ignored)")

    slug = record.get("slug")
    if not isinstance(slug, str) or not SLUG_RE.match(slug):
        p.errors.append("slug: must match [a-z0-9-]+")
    elif slug != path.stem:
        p.errors.append(f"slug {slug!r} does not match file name {path.name!r}")

    for f in ("title", "displayDate", "summary"):
        _check_text(p, f, record.get(f), one_line=True)
    if record.get("dateBasis") is not None:
        _check_text(p, "dateBasis", record["dateBasis"], one_line=True)
    else:
        p.warnings.append("dateBasis: missing (say why the incident is filed under this date)")

    try:
        sort_key(record.get("sortDate", ""))
    except (ValueError, TypeError):
        p.errors.append("sortDate: must be YYYY, YYYY-MM or YYYY-MM-DD")

    fields = record.get("fields")
    if (not isinstance(fields, list) or not fields
            or not all(isinstance(f, str) and f.strip() for f in fields)):
        p.errors.append("fields: must be a non-empty list of strings")

    if status not in STATUSES:
        p.errors.append(f"status: must be one of {STATUSES}")
    reviewed_on = record.get("reviewedOn")
    if reviewed_on is not None and not (isinstance(reviewed_on, str) and DAY_RE.match(reviewed_on)):
        p.errors.append("reviewedOn: must be null or YYYY-MM-DD")
    if status == PUBLISHED_STATUS and not reviewed_on:
        p.errors.append("reviewedOn: required once status is 'reviewed'")

    # Sources
    source_ids: set[str] = set()
    sources = record.get("sources")
    if not isinstance(sources, list) or not sources:
        p.errors.append("sources: must be a non-empty list")
        sources = []
    for i, src in enumerate(sources):
        where = f"sources[{i}]"
        if not isinstance(src, dict):
            p.errors.append(f"{where}: must be an object")
            continue
        sid = src.get("id")
        if not isinstance(sid, str) or not SLUG_RE.match(sid):
            p.errors.append(f"{where}.id: must match [a-z0-9-]+")
        elif sid in source_ids:
            p.errors.append(f"{where}.id: duplicate {sid!r}")
        else:
            source_ids.add(sid)
        _check_text(p, f"{where}.title", src.get("title"), one_line=True)
        url = src.get("url")
        if url == PLACEHOLDER:
            p.unfinished(f"{where}.url: placeholder {PLACEHOLDER!r}")
        elif not isinstance(url, str) or not re.match(r"^https?://\S+$", url):
            p.errors.append(f"{where}.url: must be an http(s) URL")

    # Paragraph lists
    for sec in PARAGRAPH_LISTS:
        items = record.get(sec)
        if items is None and sec not in REQUIRED_NONEMPTY:
            items = []
        if not isinstance(items, list):
            p.errors.append(f"{sec}: must be a list")
            continue
        if not items:
            if sec in REQUIRED_NONEMPTY:
                p.errors.append(f"{sec}: must not be empty")
            else:
                p.warnings.append(OPTIONAL_WARNINGS[sec])
        for i, para in enumerate(items):
            _check_paragraph(p, f"{sec}[{i}]", para, source_ids, research=(sec == "research"))

    t_errors, t_warnings, t_unfinished = validate_timeline(
        record.get("timeline"), source_ids, record.get("sortDate"))
    p.errors.extend(t_errors)
    p.warnings.extend(t_warnings)
    for msg in t_unfinished:
        p.unfinished(msg)

    general = record.get("general")
    if isinstance(general, list) and not any(
            isinstance(x, dict) and "governance" in str(x.get("text", "")).lower()
            for x in general):
        p.warnings.append("general: no paragraph points the reader to Advocacy & governance")

    # Unused sources are allowed but worth a look.
    cited = {sid for sec in (*PARAGRAPH_LISTS, "timeline") if isinstance(record.get(sec), list)
             for x in record[sec] if isinstance(x, dict)
             for sid in (x.get("sourceIds") or []) if isinstance(sid, str)}
    for sid in sorted(source_ids - cited):
        p.warnings.append(f"source {sid!r} is never cited")

    return p.errors, p.warnings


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

        publish = record.get("status") == PUBLISHED_STATUS or include_drafts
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


def asset_url(prefix: str, name: str) -> str:
    """Asset link with a content hash, so browsers fetch a changed file instead of a cached one."""
    path = ASSETS_DIR / name
    version = hashlib.sha256(path.read_bytes()).hexdigest()[:10] if path.is_file() else ""
    return f"{prefix}assets/{e(name)}" + (f"?v={version}" if version else "")


def page(title: str, body: str, prefix: str, styles: list[str], scripts: list[str]) -> str:
    links = "".join(f'<link rel="stylesheet" href="{asset_url(prefix, s)}">' for s in styles)
    js = "".join(f'<script src="{asset_url(prefix, s)}" defer></script>' for s in scripts)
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
            draft = "" if r["status"] == PUBLISHED_STATUS else \
                f'<span class="card-status">{e(r["status"])}</span>'
            parts.append(
                f'<li><a class="card" href="cases/{e(r["slug"])}/">'
                f'<time class="card-date" datetime="{e(r["sortDate"])}">{tx(r["displayDate"])}</time>'
                f'<span class="card-title">{tx(r["title"])}</span>'
                f'<span class="card-summary">{tx(r["summary"])}</span>'
                f'<span class="card-field">{tx(" · ".join(r["fields"]))}</span>'
                f'{draft}</a></li>')
        parts.append("</ol></section>")
    parts.append("</main>")
    return page(title, "\n".join(parts), "", ["timeline.css"], [])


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
                "../", ["timeline.css"], [])


SECTION_SUBTITLES = {
    "technical": "Why it happened",
    "research": "What research has found",
    "governance": "What can be done",
}
SECTION_TITLES = {
    "general": "What happened",
    "technical": "Technical analysis",
    "research": "Current technical research",
    "governance": "Advocacy & governance",
}


# Tabs under What happened: (panel id, tab label, sections in the panel).
CASE_TABS = (
    ("panel-technical", "Technical", ("technical", "research")),
    ("panel-governance", "Advocacy & governance", ("governance",)),
)


def _fallback_render_case(record: dict) -> str:
    """Minimal case page used until scripts/case_page.py (Begüm) lands."""
    src_index = {s["id"]: n for n, s in enumerate(record["sources"], 1)}

    def cites(ids: list[str]) -> str:
        return "".join(f' <a class="cite" href="#src-{e(i)}">[{src_index[i]}]</a>' for i in ids)

    def para(p: dict) -> str:
        rel = (f'<span class="relation">{e(RELATIONS[p["relation"]])}</span> '
               if "relation" in p else "")
        return f'<p>{rel}{tx(p["text"])}{cites(p["sourceIds"])}</p>'

    todos = count_todos(record) if record.get("status") != PUBLISHED_STATUS else 0
    draft_note = (f'<p class="draft-note">Draft · {todos} open TODO{"s" if todos != 1 else ""}'
                  ' <span class="todo-key"><mark class="todo"><span class="todo-tag">TODO</span>'
                  ' unfinished</mark></span></p>' if todos else
                  '<p class="draft-note">Draft</p>' if record.get("status") != PUBLISHED_STATUS else "")
    out = ['<nav class="crumbs"><a href="../../">← All incidents</a></nav>',
           '<main class="case"><header>', draft_note,
           f'<p class="case-date">{tx(record["displayDate"])}</p>',
           f'<h1>{tx(record["title"])}</h1>',
           *([f'<div class="case-lead">{"".join(para(x) for x in record["lead"])}</div>']
             if record.get("lead") else [f'<p class="case-summary">{tx(record["summary"])}</p>']),
           f'<p class="case-fields">{tx(" · ".join(record["fields"]))}</p>']
    if record.get("dateBasis"):
        out.append(f'<p class="date-note">{tx(record["dateBasis"])}</p>')
    timeline = render_incident_timeline(record)
    toc = ([("timeline", "Timeline")] if timeline else []) + \
        [(s, SECTION_TITLES[s]) for s in SECTION_IDS]
    out.append('<nav class="toc">' + " · ".join(
        f'<a href="#{s}">{e(t)}</a>' for s, t in toc) + "</nav></header>")
    out.append(timeline)

    def section(sec: str) -> str:
        body = [f'<section id="{sec}"><h2>{e(SECTION_TITLES[sec])}</h2>']
        if sec in SECTION_SUBTITLES:
            body.append(f'<p class="section-subtitle">{e(SECTION_SUBTITLES[sec])}</p>')
        body.extend(para(p) for p in record[sec])
        if sec == "general":
            if record.get("uncertainty"):
                body.append('<h3>What is still uncertain</h3>')
                body.extend(para(p) for p in record["uncertainty"])
        if sec == "research" and record.get("reviewedOn"):
            body.append(f'<p class="reviewed">Last reviewed {e(record["reviewedOn"])}</p>')
        body.append("</section>")
        return "".join(body)

    out.append(section("general"))
    # Below What happened, the other sections sit in tabs (assets/case-tabs.js).
    # Without JavaScript they stay stacked sections.
    out.append(f'<div class="case-tabs" data-case-tabs="Case details">')
    for panel_id, label, secs in CASE_TABS:
        out.append(f'<div class="case-tab-panel" id="{panel_id}" data-tab="{e(label)}">'
                   + "".join(section(sec) for sec in secs) + "</div>")
    out.append("</div>")
    out.append('<section id="sources"><h2>Sources</h2><ol>')
    for s in record["sources"]:
        url = s["url"]
        link = (f'<a href="{e(url)}" rel="noopener">{tx(s["title"])}</a>'
                if url != PLACEHOLDER else
                f'{tx(s["title"])} <mark class="todo"><span class="todo-tag">TODO</span>'
                ' link not checked yet</mark>')
        out.append(f'<li id="src-{e(s["id"])}">{link}</li>')
    out.append("</ol></section></main>")
    return page(record["title"], "\n".join(out), "../../",
                ["timeline.css", TIMELINE_CSS, "case-tabs.css"] + optional_assets("case.css"),
                ["case-tabs.js"] + optional_assets("case.js"))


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
    drafts = sum(r["status"] != PUBLISHED_STATUS for r in records)
    print(f"Built {len(records)} case page(s) into {out_dir.relative_to(ROOT)}/"
          + (f" ({drafts} not reviewed, preview only)" if drafts else ""))


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    build()


if __name__ == "__main__":
    main()

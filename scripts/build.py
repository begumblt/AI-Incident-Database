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
from incident_timeline import validate_timeline  # noqa: E402
from text_marks import text as tx  # noqa: E402  (escape + mark TODO)

ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content" / "incidents"
SITE_CONFIG = ROOT / "content" / "site.json"
ASSETS_DIR = ROOT / "assets"
OUT_DIR = ROOT / "docs"
KEEP_IN_OUT = {"CNAME"}  # files in docs/ that survive a rebuild

# Agreed schema (project page, "Shared implementation agreement").
PARAGRAPH_LISTS = ("lead", "relevance", "general", "uncertainty", "technical", "gaps", "research",
                   "pathways", "governance", "verification")
REQUIRED_NONEMPTY = ("general", "technical", "research", "governance")
OPTIONAL_WARNINGS = {  # warning when an optional paragraph list is missing or empty
    "lead": "lead: missing (summary is shown instead; write a longer cited opening)",
    "uncertainty": "uncertainty: empty (say what is still uncertain)",
    "relevance": "relevance: empty (say why the incident matters for AI safety)",
    "gaps": "gaps: empty (the Technical gaps in safety view is missing)",
    "pathways": "pathways: empty (say where a newcomer can start on this problem)",
    "verification": "verification: empty (say how the record was checked and what could not be)",
}
# How well a paragraph's claim is established (optional paragraph field `label`).
LABELS = {
    "established": "Established",
    "reported": "Reported",
    "inferred": "Our reading",
    "unverified": "Not verified",
}
KNOWN_FIELDS = {
    "slug", "title", "displayDate", "sortDate", "dateBasis", "eventDate", "disclosureDate",
    "fields", "severity", "summary",
    *PARAGRAPH_LISTS, "timeline", "sources", "reviewedOn", "evidenceUpdatedOn", "status",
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
    allowed = {"text", "sourceIds", "label", "heading"} | ({"relation"} if research else set())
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
    if para.get("label") is not None and para["label"] not in LABELS:
        p.errors.append(f"{where}.label: must be one of {sorted(LABELS)}")
    if para.get("heading") is not None:
        _check_text(p, f"{where}.heading", para["heading"], one_line=True)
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
    for f in ("eventDate", "disclosureDate"):  # shown side by side on the overview
        if record.get(f) is not None:
            _check_text(p, f, record[f], one_line=True)
        else:
            p.warnings.append(f"{f}: missing (the overview names the event and its disclosure separately)")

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
    severity = record.get("severity")
    if severity is None:
        p.warnings.append("severity: missing (rate how worrying the incident is, 1 to 4; see the rubric in SCHEMA.md)")
    elif not (isinstance(severity, dict) and severity.get("level") in (1, 2, 3, 4)
              and isinstance(severity.get("basis"), str) and severity["basis"].strip()
              and not set(severity) - {"level", "basis"}):
        p.errors.append("severity: must be {\"level\": 1-4, \"basis\": \"one or two sentences\"}")
    reviewed_on = record.get("reviewedOn")
    if reviewed_on is not None and not (isinstance(reviewed_on, str) and DAY_RE.match(reviewed_on)):
        p.errors.append("reviewedOn: must be null or YYYY-MM-DD")
    if status == PUBLISHED_STATUS and not reviewed_on:
        p.errors.append("reviewedOn: required once status is 'reviewed'")
    evidence_on = record.get("evidenceUpdatedOn")
    if evidence_on is not None and not (isinstance(evidence_on, str) and DAY_RE.match(evidence_on)):
        p.errors.append("evidenceUpdatedOn: must be null or YYYY-MM-DD")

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


def head_extras(prefix: str) -> str:
    from case_page import head_extras as extras
    return extras(prefix)


def footer(prefix: str) -> str:
    from case_page import site_footer
    return site_footer(prefix)


def header(prefix: str) -> str:
    from case_page import site_header
    return site_header(prefix)


def asset_url(prefix: str, name: str) -> str:
    """Asset link with a content hash, so browsers fetch a changed file instead of a cached one."""
    path = ASSETS_DIR / name
    version = hashlib.sha256(path.read_bytes()).hexdigest()[:10] if path.is_file() else ""
    return f"{prefix}assets/{e(name)}" + (f"?v={version}" if version else "")


def version_imports(assets: Path) -> None:
    """Add a content hash to each CSS @import, like asset_url does for page links, so a
    browser fetches a changed tokens.css or case.css instead of keeping an old copy."""
    def tag(m: re.Match) -> str:
        target = ASSETS_DIR / m.group(1)
        if not target.is_file():
            return m.group(0)
        return f'@import url("{m.group(1)}?v={hashlib.sha256(target.read_bytes()).hexdigest()[:10]}")'
    for css in assets.glob("*.css"):
        text = css.read_text(encoding="utf-8")
        new = re.sub(r'@import url\("([^"?]+)"\)', tag, text)
        if new != text:
            css.write_text(new, encoding="utf-8")


def page(title: str, body: str, prefix: str, styles: list[str], scripts: list[str]) -> str:
    links = "".join(f'<link rel="stylesheet" href="{asset_url(prefix, s)}">' for s in styles)
    js = "".join(f'<script src="{asset_url(prefix, s)}" defer></script>' for s in scripts)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
{head_extras(prefix)}
{links}{js}
</head>
<body>
{header(prefix)}
{body}
{footer(prefix)}
</body>
</html>
"""


def render_timeline(records: list[dict], site: dict) -> str:
    """The overview: filters, shared timeline, list and detail panels (scripts/overview_page.py)."""
    from overview_page import render_overview
    return render_overview(records, site, page, PUBLISHED_STATUS)


def render_impressum(site: dict) -> str:
    pub = site.get("publisher")
    if pub:
        lines = [pub.get("name", "")] + list(pub.get("address", []))
        body = "<br>".join(e(l) for l in lines if l)
        if pub.get("email"):
            body += f'<br><a href="mailto:{e(pub["email"])}">{e(pub["email"])}</a>'
    else:
        body = "Publisher details are pending team sign-off."
    sys.path.insert(0, str(ROOT / "scripts"))
    from case_page import next_band  # type: ignore[import-not-found]
    return page("Impressum", f'<main id="main"><div class="wrap"><div class="plain"><h1>Impressum</h1><p>{body}</p></div></div>{next_band()}</main>',
                "../", ["timeline.css"], [])


DEFAULT_TEAM = ["Begüm", "Nikola", "Julius"]


def render_about(site: dict) -> str:
    """About page: what the database is, who makes it and why. Team names come from site.json `team`."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from case_page import LINKS, next_band, names  # type: ignore[import-not-found]
    name = site.get("siteTitle", "Faultwake")
    team = site.get("team") or [{"name": n} for n in DEFAULT_TEAM]
    people = "".join(
        f'<li><span class="person-name">{e(m["name"])}</span>'
        + (f'<span class="person-role">{e(m["role"])}</span>' if m.get("role") else "") + "</li>"
        for m in team)
    body = f"""<main id="main"><section class="about-hero"><div class="wrap">
<p class="hero-kicker">About</p>
<h1>Real AI incidents, documented for readers from all backgrounds</h1>
<p class="intro">{e(name)} is written for readers from all backgrounds, anywhere in the world:
students, researchers, engineers, journalists, policymakers and anyone else who wants to understand
what went wrong or work on the problems behind it. No technical knowledge is needed to start.</p>
</div></section>
<div class="wrap about-body">
<section aria-labelledby="team-h"><h2 id="team-h">Who makes it</h2>
<ul class="people">{people}</ul>
<p>The database is a project run by three organisers of the
<a href="{LINKS["maissi"]}">Munich AI Safety Student Initiative (MAISSI)</a>:
{e(names([m["name"] for m in team]))}.</p></section>
<section aria-labelledby="why-h"><h2 id="why-h">Why it exists</h2>
<p>Real incidents are one of the clearest ways into AI safety. Each record follows one incident
from what happened to what it shows about keeping advanced AI systems under control: where
oversight failed, which safety problems are still open, who is researching them, and which
governance decisions are at stake. It is written for people who may want to work on these
problems, and every record ends with places to start.</p>
<p>Each incident is told in five views, so every reader has a way in: a general overview in plain
language, a technical overview, the gaps in safety it exposes, the research on it, and what
advocates and policymakers can do.</p>
<p>Credibility comes first. Every claim links to its source, the event and its disclosure are
dated separately, and claims are marked as established, reported, our own reading or not
verified. A person reviews every record before it is published.
<a href="../index.html#method">How we check</a> explains the marks.</p></section>
<section aria-labelledby="contact-h"><h2 id="contact-h">Corrections and contributions</h2>
<p>Found an error, or know an incident we should cover?
<a href="{LINKS["issue"]}">Open an issue on GitHub</a>. The records and the code are
<a href="{LINKS["repo"]}">public</a>, so every change can be traced.</p></section>
</div>{next_band()}</main>"""
    return page(f"About | {name}", body, "../", ["overview.css"], [])


def get_case_renderer():
    """Case pages are rendered by scripts/case_page.py (see the contract in SCHEMA.md)."""
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        from case_page import render_case  # type: ignore[import-not-found]
    except ModuleNotFoundError as exc:
        if exc.name != "case_page":
            raise
        sys.exit("scripts/case_page.py is missing: it renders the case pages.")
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
        version_imports(out_dir / "assets")
    (out_dir / ".nojekyll").touch()
    write(out_dir / "index.html", render_timeline(records, site))
    write(out_dir / "impressum" / "index.html", render_impressum(site))
    write(out_dir / "about" / "index.html", render_about(site))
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

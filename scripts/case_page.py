"""Render a case for docs/cases/<slug>/index.html.

Layout: the site header; a hero band with the
title, the lead and an at-a-glance row (event, disclosure, sources, status); a
sticky bar with the sections; the dated timeline; the five views as sections
(General overview, Technical overview, Technical gaps in safety, Current
technical research, Advocacy & governance); verification notes; numbered
references; and a dark band that points readers to places to start in AI safety.
Claims cite sources as footnote numbers; timeline entries link straight to
their source and show its domain.

The paragraph, label and timeline helpers here are also used by the overview
(scripts/overview_page.py), so both pages mark claims the same way.
"""
import math
import random
import re
import sys
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from incident_timeline import (KINDS, MONTHS, date_key, date_label,  # noqa: E402
                               day_number, sorted_entries)

import json  # noqa: E402

# The site's own name and team come from content/site.json, so they are set in one place.
_SITE_JSON = Path(__file__).resolve().parent.parent / "content" / "site.json"
SITE = json.loads(_SITE_JSON.read_text(encoding="utf-8")) if _SITE_JSON.exists() else {}
SITE_NAME = SITE.get("siteTitle", "Faultwake")
TEAM = [m["name"] for m in SITE.get("team") or []]

# The database is run by three MAISSI organisers for readers from all backgrounds anywhere.
# It sends them on to AISafety.com's worldwide listings.
LINKS = {
    "training": "https://aisafety.com/training",
    "communities": "https://aisafety.com/communities",
    "advisors": "https://aisafety.com/advisors",
    "jobs": "https://aisafety.com/jobs",
    "aisafety": "https://aisafety.com/",
    "maissi": "https://munichaisafety.com/student-initiative/",
    "repo": "https://github.com/begumblt/Faultwake",
    "issue": "https://github.com/begumblt/Faultwake/issues/new",
}


def names(people: list[str]) -> str:
    """'A', 'A and B', 'A, B and C'."""
    return people[0] if len(people) == 1 else ", ".join(people[:-1]) + " and " + people[-1] if people else ""


_LOGO_COUNT = [0]


def logo_svg(cls: str = "mh-logo", title: str = "") -> str:
    """The Faultwake mark, redrawn from the logo: a navy radar dial with an amber sweep
    and blip, two range rings and a fault line. Colours come from tokens.css
    (--ink, --steel, --signal) with the logo's own values as fallbacks."""
    _LOGO_COUNT[0] += 1
    n = _LOGO_COUNT[0]
    label = f'<title>{escape(title)}</title>' if title else ""
    aria = 'role="img"' if title else 'aria-hidden="true" focusable="false"'
    sig, ink, steel = "var(--signal, #f5a524)", "var(--ink, #13202e)", "var(--steel, #a9b1b6)"
    return (f'<svg class="{cls}" viewBox="0 0 64 64" {aria}>{label}'
            f'<defs><clipPath id="fw-dial-{n}"><circle cx="32" cy="32" r="31"/></clipPath>'
            f'<linearGradient id="fw-sweep-{n}" x1="29" y1="2" x2="60" y2="17" gradientUnits="userSpaceOnUse">'
            f'<stop offset="0" style="stop-color:{sig};stop-opacity:0"/>'
            f'<stop offset="1" style="stop-color:{sig};stop-opacity:.95"/></linearGradient></defs>'
            f'<circle cx="32" cy="32" r="31" style="fill:{ink}"/>'
            f'<g clip-path="url(#fw-dial-{n})">'
            f'<path d="M31.8 30.8 L29.1 0 A31 31 0 0 1 64 13.9 Z" fill="url(#fw-sweep-{n})"/>'
            f'<g style="fill:none;stroke:{steel};stroke-width:.9;stroke-linecap:round">'
            '<path d="M19.7 34.1 A12.6 12.6 0 1 1 42.1 23.5"/>'
            '<path d="M10.2 36.6 A22.6 22.6 0 1 1 50.3 17.8"/></g>'
            f'<path d="M31.8 30.8 L59.2 16.4" style="stroke:{sig};stroke-width:1.2"/>'
            '<polyline points="8,52.6 27.3,45.4 34,46.2 39,37.9 45.7,37 64,31.4" '
            f'style="fill:none;stroke:{steel};stroke-width:.9;stroke-linejoin:round"/></g>'
            f'<circle cx="31.8" cy="30.8" r="2.6" style="fill:{sig}"/></svg>')


def radar_svg(seed: int = 7, blips: int = 12, size: int = 520) -> str:
    """Hero drawing: a radar screen with range rings, a slow sweep, incident blips and
    a fault line, in the logo's style."""
    rnd = random.Random(seed)
    c = size / 2
    rings = "".join(f'<circle cx="{c}" cy="{c}" r="{c * k:.0f}"/>' for k in (.25, .5, .75, .98))
    cross = (f'<line x1="{c}" y1="{c * .02:.0f}" x2="{c}" y2="{size - c * .02:.0f}"/>'
             f'<line x1="{c * .02:.0f}" y1="{c}" x2="{size - c * .02:.0f}" y2="{c}"/>')
    dots = []
    for i in range(blips):
        r = c * rnd.uniform(.18, .9)
        a = rnd.uniform(0, 2 * math.pi)
        x, y = c + r * math.cos(a), c + r * math.sin(a)
        big = i % 4 == 0
        dots.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{5 if big else 3.2}"'
                    + (f' class="blip-on" style="animation-delay:-{i * 1.7 % 12:.1f}s"' if big else "") + "/>")
    pts, x = [], 0.0
    while x < size:
        pts.append(f"{x:.0f},{c + c * .38 + rnd.uniform(-c * .16, c * .16):.0f}")
        x += rnd.uniform(c * .12, c * .3)
    pts.append(f"{size},{c + c * .1:.0f}")
    sweep_end = (c + c * .98 * math.cos(-0.5), c + c * .98 * math.sin(-0.5))
    sweep_start = (c + c * .98 * math.cos(-1.6), c + c * .98 * math.sin(-1.6))
    return (f'<svg class="radar" viewBox="0 0 {size} {size}" aria-hidden="true" focusable="false">'
            f'<defs><clipPath id="radar-clip"><circle cx="{c}" cy="{c}" r="{c * .98:.0f}"/></clipPath>'
            f'<linearGradient id="radar-sweep" x1="{sweep_start[0]:.0f}" y1="{sweep_start[1]:.0f}" '
            f'x2="{sweep_end[0]:.0f}" y2="{sweep_end[1]:.0f}" gradientUnits="userSpaceOnUse">'
            '<stop offset="0" style="stop-color:var(--signal);stop-opacity:0"/>'
            '<stop offset="1" style="stop-color:var(--signal);stop-opacity:.5"/></linearGradient></defs>'
            f'<circle class="radar-face" cx="{c}" cy="{c}" r="{c * .98:.0f}"/>'
            f'<g class="radar-grid">{rings}{cross}</g>'
            f'<g clip-path="url(#radar-clip)"><g class="radar-sweep" style="transform-origin:{c}px {c}px">'
            f'<path d="M{c} {c} L{sweep_start[0]:.0f} {sweep_start[1]:.0f} '
            f'A{c * .98:.0f} {c * .98:.0f} 0 0 1 {sweep_end[0]:.0f} {sweep_end[1]:.0f} Z" fill="url(#radar-sweep)"/>'
            f'<line x1="{c}" y1="{c}" x2="{sweep_end[0]:.0f}" y2="{sweep_end[1]:.0f}" class="radar-needle"/></g>'
            f'<polyline class="radar-fault" points="{" ".join(pts)}"/></g>'
            f'<g class="radar-blips">{"".join(dots)}</g>'
            f'<circle cx="{c}" cy="{c}" r="5" class="radar-core"/></svg>')


def head_extras(prefix: str = "") -> str:
    """Favicon: the Faultwake mark."""
    return f'<link rel="icon" href="{prefix}assets/faultwake-mark.svg" type="image/svg+xml">'


def site_header(prefix: str = "") -> str:
    """The header shared by every page; `prefix` leads back to the site root."""
    return (
        '<a class="skip" href="#main">Skip to content</a>'
        '<header class="mh"><div class="wrap">'
        f'<a class="mh-brand" href="{prefix}index.html">{logo_svg()}<span class="mh-mark">{escape(SITE_NAME)}</span></a>'
        f'<nav class="mh-nav" aria-label="Site"><a href="{prefix}index.html#incidents">Incidents</a>'
        f'<a href="{prefix}index.html#method">How we check</a>'
        f'<a href="{prefix}about/index.html">About</a></nav>'
        '<a class="btn btn-primary btn-small" href="#get-involved">Get involved</a>'
        '</div></header>')


def site_footer(prefix: str = "") -> str:
    """Footer: the database's pages, places to start in AI safety, contributing, legal."""
    def col(title, links):
        items = "".join(f'<li><a href="{url}">{escape(name)}</a></li>' for name, url in links)
        return f'<div class="mf-col"><p class="mf-h">{escape(title)}</p><ul>{items}</ul></div>'
    made_by = (f'<p>A project run by three organisers of <a href="{LINKS["maissi"]}">MAISSI</a>: '
               f'{escape(names(TEAM))}.</p>' if len(TEAM) == 3 else
               f'<p>A project run by organisers of <a href="{LINKS["maissi"]}">MAISSI</a>: '
               f'{escape(names(TEAM))}.</p>' if TEAM else "")
    return (
        '<footer class="mf"><div class="wrap">'
        f'<div class="mf-about"><p class="mf-name">{logo_svg("")}{escape(SITE_NAME)}</p>'
        '<p>Real AI incidents, documented with their sources, for readers from all backgrounds.</p>'
        f'{made_by}</div>'
        + col("Database", [("All incidents", f"{prefix}index.html#incidents"),
                           ("How we check", f"{prefix}index.html#method"),
                           ("About", f"{prefix}about/index.html")])
        + col("Start in AI safety", [("Courses and fellowships ↗", LINKS["training"]),
                                     ("Communities ↗", LINKS["communities"]),
                                     ("Free advising ↗", LINKS["advisors"]),
                                     ("Jobs ↗", LINKS["jobs"])])
        + col("Contribute", [("Report an error ↗", LINKS["issue"]),
                             ("Source on GitHub ↗", LINKS["repo"])])
        + col("Legal", [("Impressum", f"{prefix}impressum/index.html")])
        + '</div></footer>')


def next_band(intro: str = "Every incident here points to open technical and governance problems. "
                           "Wherever you are, these are good places to start.") -> str:
    """Dark band that sends a reader on to AI safety work, anywhere in the world."""
    cards = (
        ("Take a course or fellowship", "Fellowships, bootcamps and courses, online and in person.",
         LINKS["training"]),
        ("Find a group near you", "Groups that discuss and work on AI safety, online and in person.",
         LINKS["communities"]),
        ("Talk to an advisor", "Free one-to-one calls on how you could contribute.", LINKS["advisors"]),
    )
    items = "".join(
        f'<a class="next-card" href="{url}"><span class="next-title">{escape(title)} <span aria-hidden="true">→</span></span>'
        f'<span class="next-text">{escape(body)}</span></a>' for title, body, url in cards)
    return ('<section class="band next" id="get-involved" data-theme="dark" aria-labelledby="next-h"><div class="wrap">'
            '<h2 id="next-h">Work on problems like this</h2>'
            f'<p class="intro">{intro}</p><div class="next-grid">{items}</div>'
            f'<p class="next-credit">Listings from <a href="{LINKS["aisafety"]}">AISafety.com</a>, '
            'which collects AI safety programmes, groups and advisors worldwide.</p></div></section>')


def review_notice(message: str) -> str:
    """Bar under the header that says the cases are soon to be human reviewed."""
    return ('<div class="review-notice" role="note"><div class="wrap">'
            f'<p><b>Soon to be human reviewed.</b> {escape(message)} '
            '<a href="#method-link">How we check</a></p></div></div>')


# The article's sections in reading order: (anchor id, heading, record list, subtitle).
# The five views are the user's standard; `relevance` and `verification` frame them.
SECTIONS = (
    ("relevance", "Why it matters for AI safety", "relevance",
     "What this case is evidence of, and what it is not"),
    ("general", "General overview", "general", "What happened, who was affected, what is certain"),
    ("technical", "Technical overview", "technical", "How it happened, in technical terms"),
    ("gaps", "Technical gaps in safety", "gaps", "What was missing"),
    ("research", "Current technical research", "research", "What research has found"),
    ("governance", "Advocacy & governance", "governance", "Who decides, and what can be done"),
    ("verification", "Verification notes", "verification",
     "How this record was checked and what could not be"),
)

# How well a claim is established (paragraph field `label`): (short name, what it means).
LABELS = {
    "established": ("Established", "A primary source we opened states it, or two independent "
                                   "parties confirm it."),
    "reported": ("Reported", "Rests on one party's account and is not independently confirmed."),
    "inferred": ("Our reading", "Our own interpretation or proposal, not a source's statement."),
    "unverified": ("Not verified", "The source could not be opened, or the claim could not be "
                                   "confirmed."),
}
# What a dated entry is (timeline field `kind`): what the kind means.
KIND_NOTES = {
    "event": "Something that happened in the incident itself.",
    "disclosure": "Someone made it public.",
    "response": "An action taken because of it.",
    "research": "A study or replication.",
    "context": "Wider law, policy or events, not caused by this incident.",
}
RELATION = {"direct": "Direct follow-up", "related": "Related research"}

# Unfinished work in drafts: a mark runs from "TODO" to the end of its sentence.
# Reviewed records cannot contain TODO (the build fails), so marks only appear in drafts.
PLACEHOLDER = "TODO"
TODO_RE = re.compile(r"\bTODO\b:?\s*((?:[^.]|\.(?!\s|$))*\.?)")


def todo_mark(note: str = "") -> str:
    return ('<mark class="todo"><span class="todo-tag">TODO</span>'
            + (f" {note}" if note else "") + "</mark>")


def text(value) -> str:
    """Escape record text and mark each TODO note. Element content only, not attributes."""
    escaped = escape(str(value))
    if PLACEHOLDER not in escaped:
        return escaped
    return TODO_RE.sub(lambda m: todo_mark(m.group(1).strip()), escaped)


def count_todos(value) -> int:
    if isinstance(value, str):
        return len(re.findall(r"\bTODO\b", value))
    if isinstance(value, dict):
        return sum(count_todos(v) for v in value.values())
    if isinstance(value, list):
        return sum(count_todos(v) for v in value)
    return 0


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "part"


# --------------------------------------------------------------------------
# Marks shared with the overview
# --------------------------------------------------------------------------

def label_pill(key) -> str:
    """The verification label of a paragraph as a small pill; "" without a label."""
    if key not in LABELS:
        return ""
    name, meaning = LABELS[key]
    return f'<span class="vlabel vlabel-{key}" title="{escape(meaning)}">{escape(name)}</span> '


def label_legend() -> str:
    items = "".join(f'<li><span class="vlabel vlabel-{key}">{escape(name)}</span> {escape(meaning)}</li>'
                    for key, (name, meaning) in LABELS.items())
    return ('<details class="legend"><summary>How claims are marked</summary>'
            f'<ul>{items}<li>A paragraph without a mark is sourced as cited and carries any '
            'caveat in its own wording.</li></ul></details>')


def kind_pill(kind) -> str:
    if kind not in KINDS:
        return ""
    return (f'<span class="kind kind-{kind}" title="{escape(KIND_NOTES[kind])}">'
            f'{escape(KINDS[kind])}</span> ')


def checked_url(source) -> str | None:
    """The source's URL if it is a usable http(s) link; None for a TODO placeholder."""
    if source["url"] == PLACEHOLDER:
        return None
    url = urlsplit(source["url"])
    if url.scheme not in {"https", "http"} or not url.netloc:
        raise ValueError(f"Invalid source URL for {source['id']}")
    return source["url"]


def domain(source) -> str:
    url = checked_url(source)
    if not url:
        return "link not checked"
    host = urlsplit(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def make_citation(record):
    """Return citation(source_id) -> link HTML for one record's sources (overview style)."""
    sources = {source["id"]: source for source in record["sources"]}

    def citation(source_id):
        source = sources[source_id]
        url = checked_url(source)
        if not url:
            return f'{text(source["title"])} {todo_mark("link not checked yet")}'
        return f'<a href="{escape(url)}">{text(source["title"])}</a>'

    return citation


def render_paragraph(item, citation, heading_tag="h3") -> str:
    """One paragraph with its sources listed beneath it (used by the overview's panels)."""
    links = [citation(source_id) for source_id in item["sourceIds"]]
    heading = (f'<{heading_tag} class="para-heading">{text(item["heading"])}</{heading_tag}>'
               if item.get("heading") else "")
    relation = (f'<strong class="relation">{RELATION[item["relation"]]}</strong>'
                if "relation" in item else "")
    citations = '<small class="cites">' + ' · '.join(links) + '</small>' if links else ""
    return (f'{heading}{relation}<p>{label_pill(item.get("label"))}'
            f'{text(item["text"])}{citations}</p>')


# --------------------------------------------------------------------------
# The dated timeline (shared with the overview's key dates)
# --------------------------------------------------------------------------

def short_date(value: str) -> tuple[str, str]:
    """('18 Jul 2025', '04:30 UTC'), ('Jul 2025', ''), ('2025', '')."""
    y, mo, d, h, mi = date_key(value)
    if not mo:
        return str(y), ""
    day = f"{d} " if d else ""
    clock = f"{h:02d}:{mi:02d} UTC" if "T" in value else ""
    return f"{day}{MONTHS[mo - 1][:3]} {y}", clock


def gap_label(a: str, b: str) -> str:
    """'2 months later' between two dates far enough apart; '' otherwise."""
    days = day_number(b) - day_number(a)
    rough = len(a) < 10 or len(b) < 10  # a month or year alone is placed mid-period
    if days >= 548:
        n = round(days / 365.25)
        label = f"{n} years later"
    elif days >= 45:
        n = round(days / 30.44)
        label = f"{n} months later"
    else:
        return ""
    return ("About " + label) if rough else label[0].upper() + label[1:]


def anchor_index(record, entries) -> int:
    """Index of the first entry on the record's sortDate (the date it is filed under); -1 if none."""
    sort_day = date_key(record["sortDate"])[:3]
    return next((i for i, x in enumerate(entries) if date_key(x["date"])[:3] == sort_day), -1)


def timeline_item(entry, sources: dict, anchor=False) -> str:
    """One dated entry: date column, kind label, text linked to its first source, domains."""
    day, clock = short_date(entry["date"])
    machine = entry["date"] + ("Z" if "T" in entry["date"] else "")  # times are UTC
    kind = entry.get("kind")
    cited = [sources[i] for i in entry["sourceIds"]]
    first_url = checked_url(cited[0]) if cited else None
    body = text(entry["text"])
    if first_url:
        body = f'<a class="tle-link" href="{escape(first_url)}">{body}</a>'
    domains = []
    for source in cited:
        url = checked_url(source)
        name = escape(domain(source))
        domains.append(f'<a class="tle-domain" href="{escape(url)}" title="{text(source["title"])}">{name}</a>'
                       if url else f'<span class="tle-domain">{name}</span>')
    recorded = entry.get("displayDate")
    when = (f'<span class="tle-when">Dated in the record as: {text(recorded)}</span>'
            if recorded and recorded != date_label(entry["date"]) else "")
    classes = "tle" + (f" tle-{kind}" if kind else " tle-plain") + (" tle-anchor" if anchor else "")
    return (f'<li class="{classes}">'
            f'<time class="tle-date" datetime="{escape(machine)}">{escape(day)}'
            + (f'<span>{escape(clock)}</span>' if clock else "") + '</time>'
            f'<div class="tle-body">{kind_pill(kind)}{body} {" ".join(domains)}{when}</div></li>')


def timeline_list(pairs, sources: dict, anchor: int) -> str:
    """pairs: [(index, entry)] in date order. Returns <ol> with gap notes between far-apart dates."""
    items, previous = [], None
    for i, entry in pairs:
        if previous is not None:
            gap = gap_label(previous["date"], entry["date"])
            if gap:
                items.append(f'<li class="tle-gap" aria-hidden="true">{escape(gap)}</li>')
        items.append(timeline_item(entry, sources, i == anchor))
        previous = entry
    return f'<ol class="tle-list">{"".join(items)}</ol>'


def kind_legend(entries) -> str:
    kinds = [k for k in KINDS if any(x.get("kind") == k for x in entries)]
    if not kinds:
        return ""
    return ('<ul class="kind-legend">' + "".join(
        f'<li>{kind_pill(k)}<span>{escape(KIND_NOTES[k])}</span></li>' for k in kinds) + "</ul>")


def render_timeline(record) -> str:
    """The record's dates, oldest first. Later research and wider context fold away below."""
    entries = sorted_entries(record)
    if not entries:
        return ""
    sources = {source["id"]: source for source in record["sources"]}
    anchor = anchor_index(record, entries)
    main, extra = [], []
    for i, entry in enumerate(entries):
        folded = entry.get("kind") in ("research", "context") and i != anchor
        (extra if folded else main).append((i, entry))
    more = (f'<details class="tle-more"><summary>Later research and wider context '
            f'({len(extra)} dates)</summary>{timeline_list(extra, sources, anchor)}</details>'
            if extra else "")
    return ('<section id="timeline" class="sec" tabindex="-1" aria-labelledby="timeline-h">'
            '<h2 id="timeline-h">Timeline</h2>'
            f'{kind_legend(entries)}{timeline_list(main, sources, anchor)}{more}</section>')


# --------------------------------------------------------------------------
# The case page
# --------------------------------------------------------------------------

class Notes:
    """Numbers sources in order of first citation, for footnotes and the reference list."""

    def __init__(self, record):
        self.sources = {source["id"]: source for source in record["sources"]}
        self.order: list[str] = []

    def number(self, source_id: str) -> int:
        if source_id not in self.order:
            self.order.append(source_id)
        return self.order.index(source_id) + 1

    def refs(self, ids) -> str:
        if not ids:
            return ""
        links = ",".join(
            f'<a href="#ref-{n}" title="{text(self.sources[i]["title"])}">{n}</a>'
            for i, n in ((i, self.number(i)) for i in ids))
        return f'<sup class="fn">{links}</sup>'

    def reference_list(self) -> str:
        for source_id in self.sources:  # sources never cited still belong in the list
            self.number(source_id)
        items = []
        for n, source_id in enumerate(self.order, 1):
            source = self.sources[source_id]
            url = checked_url(source)
            title = (f'<a href="{escape(url)}">{text(source["title"])}</a>' if url
                     else f'{text(source["title"])} {todo_mark("link not checked yet")}')
            items.append(f'<li id="ref-{n}">{title} <span class="ref-domain">{escape(domain(source))}</span></li>')
        return f'<ol class="refs">{"".join(items)}</ol>'


def render_case(record) -> str:
    notes = Notes(record)
    used_ids: set[str] = set()

    def paragraphs(key, prefix):
        out, last_heading = [], None
        for item in record.get(key) or []:
            heading = item.get("heading")
            if heading and heading != last_heading:
                hid = f"{prefix}-{slugify(heading)}"
                attr = "" if hid in used_ids else f' id="{hid}" tabindex="-1"'
                used_ids.add(hid)
                out.append(f'<h3{attr}>{text(heading)}</h3>')
            last_heading = heading or last_heading
            relation = (f'<span class="relation">{RELATION[item["relation"]]}</span>'
                        if "relation" in item else "")
            out.append(f'<p>{relation}{label_pill(item.get("label"))}{text(item["text"])}'
                       f'{notes.refs(item["sourceIds"])}</p>')
        return "".join(out)

    # Reading order decides the footnote numbers: lead, timeline, sections, references.
    if record.get("lead"):
        lead = '<div class="lead">' + paragraphs("lead", "lead") + "</div>"
    else:
        lead = f'<div class="lead"><p>{text(record["summary"])}</p></div>'

    timeline = render_timeline(record)
    for entry in record.get("timeline") or []:
        for source_id in entry["sourceIds"]:
            notes.number(source_id)

    bar = [("timeline", "Timeline")] if timeline else []
    sections = []
    for sid, title, key, subtitle in SECTIONS:
        if not record.get(key):
            continue
        body = paragraphs(key, sid)
        if key == "general" and record.get("uncertainty"):
            body += ('<h3 id="uncertainty" tabindex="-1">What remains uncertain</h3>'
                     + paragraphs("uncertainty", "uncertainty"))
        if key == "research":
            if record.get("pathways"):
                body += ('<div class="pathways" id="pathways" tabindex="-1"><h3>Where to start if you '
                         'want to work on this</h3>' + paragraphs("pathways", "pathways") + "</div>")
            date = record.get("evidenceUpdatedOn") or record.get("reviewedOn")
            if date:
                body += f'<p class="updated">Evidence updated {escape(date)}</p>'
        short = {"relevance": "Why it matters", "verification": "Verification"}.get(sid, title)
        bar.append((sid, short))
        sections.append(f'<section id="{sid}" class="sec" tabindex="-1"><h2>{escape(title)}</h2>'
                        f'<p class="subtitle">{escape(subtitle)}</p>{body}</section>')
    bar.append(("sources", "Sources"))
    references = ('<section id="sources" class="sec" tabindex="-1"><h2>Sources</h2>'
                  '<p class="subtitle">Every source cited above, numbered in reading order</p>'
                  f'{notes.reference_list()}</section>')

    # At a glance: only what the record itself states.
    reviewed = record.get("status") == "reviewed"
    status = (f'Reviewed {escape(record["reviewedOn"])}' if reviewed and record.get("reviewedOn")
              else "Soon to be human reviewed")
    glance = []
    if record.get("eventDate"):
        glance.append(("Event", text(record["eventDate"])))
    if record.get("disclosureDate"):
        glance.append(("Disclosed", text(record["disclosureDate"])))
    if not glance:
        glance.append(("Filed under", text(record["displayDate"])))
    glance.append(("In the record", f'<a href="#sources">{len(record["sources"])} sources</a>'
                   + (f', <a href="#timeline">{len(record.get("timeline") or [])} dated entries</a>'
                      if record.get("timeline") else "")))
    glance.append(("Status", escape(status)
                   + (f'<span class="glance-sub">Evidence updated {escape(record["evidenceUpdatedOn"])}</span>'
                      if record.get("evidenceUpdatedOn") else "")))
    marked = {}
    for value in record.values():
        if isinstance(value, list):
            for item in value:
                if isinstance(item, dict) and item.get("label") in LABELS:
                    marked[item["label"]] = marked.get(item["label"], 0) + 1
    marks = ""
    if marked:
        marks = ('<div class="marks"><span class="marks-h">Claims marked</span>'
                 + "".join(f'<span class="mark-count">{label_pill(k)}<b>{marked[k]}</b></span>'
                           for k in LABELS if k in marked)
                 + label_legend() + "</div>")
    glance_html = ('<dl class="glance">' + "".join(
        f'<div><dt>{escape(name)}</dt><dd>{value}</dd></div>' for name, value in glance) + "</dl>")

    draft_note = ""
    if not reviewed:
        todos = count_todos(record)
        draft_note = '<span class="draft-note">Soon to be human reviewed' + (
            f' · {todos} open TODO{"s" if todos != 1 else ""} {todo_mark("unfinished")}'
            if todos else "") + "</span>"
    tags = "".join(f'<span class="tag">{text(f)}</span>' for f in record["fields"])
    basis = (f'<details class="basis"><summary>Why this date</summary>'
             f'<p>{text(record["dateBasis"])}</p></details>' if record.get("dateBasis") else "")
    nav = "".join(f'<a href="#{sid}">{escape(name)}</a>' for sid, name in bar)
    title = escape(record["title"])

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | {escape(SITE_NAME)}</title>{head_extras("../../")}<link rel="stylesheet" href="../../assets/case.css">
<script defer src="../../assets/case.js"></script></head><body class="case-page">
{site_header("../../")}
<main id="main">
{"" if reviewed else review_notice("This case was written from checked sources. Our team will go over "
                                   "its claims and links soon.").replace("#method-link", "../../index.html#method")}
<section class="case-hero"><div class="case-hero-art" aria-hidden="true">{radar_svg(seed=sum(map(ord, record["slug"])), blips=8)}</div><div class="wrap">
<p class="crumbs"><a href="../../index.html#incidents">Incidents</a> <span aria-hidden="true">/</span> {text(record["displayDate"])}</p>
<div class="hero-tags">{draft_note}{tags}</div>
<h1>{text(record["title"])}</h1>
{lead}{glance_html}{marks}{basis}
</div></section>
<nav class="viewbar" aria-label="Sections"><div class="wrap">{nav}</div></nav>
<div class="wrap case-body">{timeline}{"".join(sections)}{references}</div>
{next_band("This record links each problem to the research and governance work on it. "
           "Wherever you are, these are good places to start.")}
</main>
{site_footer("../../")}
</body></html>"""

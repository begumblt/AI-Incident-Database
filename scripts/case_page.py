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
import hashlib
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


_SVG_COUNT = [0]


def _uid(prefix: str) -> str:
    _SVG_COUNT[0] += 1
    return f"{prefix}-{_SVG_COUNT[0]}"


# The logo's signal wave in a 76 x 38 box: a short flat line, a small bump with the
# glowing dot, a tall peak, a flat tail.
LOGO_WAVE = ("M2 34 L7.5 34 C11.5 34 15.5 26.3 19.4 26.3 C23.5 26.3 27 33.4 32.3 33.4 "
             "C40.5 33.4 44.5 4 49.8 4 C55.2 4 57.5 33.8 63 33.8 L74 34")


def logo_svg(cls: str = "mh-logo", title: str = "") -> str:
    """The Faultwake mark: the logo's signal wave, ink fading to the red signal at the peak.
    Colours come from tokens.css (--text, --signal) with the logo's values as fallbacks."""
    g = _uid("fw-grad")
    label = f'<title>{escape(title)}</title>' if title else ""
    aria = 'role="img"' if title else 'aria-hidden="true" focusable="false"'
    ink, sig = "var(--text, #14212f)", "var(--signal, #d4372a)"
    return (f'<svg class="{cls}" viewBox="0 0 76 38" {aria}>{label}'
            f'<defs><linearGradient id="{g}" x1="2" y1="0" x2="74" y2="0" gradientUnits="userSpaceOnUse">'
            f'<stop offset="0" style="stop-color:{ink}"/><stop offset=".2" style="stop-color:{ink}"/>'
            f'<stop offset=".3" style="stop-color:{sig}"/><stop offset=".45" style="stop-color:{ink};stop-opacity:.85"/>'
            f'<stop offset=".66" style="stop-color:{sig}"/><stop offset=".86" style="stop-color:{sig};stop-opacity:.7"/>'
            f'<stop offset="1" style="stop-color:{ink}"/></linearGradient></defs>'
            f'<path d="{LOGO_WAVE}" style="fill:none;stroke:url(#{g});stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round"/>'
            f'<circle cx="19.4" cy="26.3" r="4.6" style="fill:{sig};opacity:.18"/>'
            f'<circle cx="19.4" cy="26.3" r="2.3" style="fill:{sig}"/></svg>')


def _wave_path(rises, base: float, w: float) -> str:
    """A flat line with smooth rises; each rise is (centre x, height, half width)."""
    d = f"M0 {base}"
    for cx, h, half in rises:
        x0, x1 = cx - half, cx + half
        d += (f" L{x0:.0f} {base} C{x0 + half * .45:.0f} {base} {cx - half * .35:.0f} {base - h:.0f} {cx} {base - h:.0f}"
              f" C{cx + half * .35:.0f} {base - h:.0f} {x1 - half * .45:.0f} {base} {x1:.0f} {base}")
    return d + f" L{w} {base}"


def _wave(cls: str, w: int, vh: int, d: str, dots: str) -> str:
    g = _uid("wave-grad")
    return (f'<svg class="{cls}" viewBox="0 0 {w} {vh}" preserveAspectRatio="xMaxYMax slice" aria-hidden="true" focusable="false">'
            f'<defs><linearGradient id="{g}" x1="0" y1="0" x2="{w}" y2="0" gradientUnits="userSpaceOnUse">'
            '<stop offset="0" style="stop-color:var(--text);stop-opacity:.25"/>'
            '<stop offset=".3" style="stop-color:var(--text);stop-opacity:.45"/>'
            '<stop offset=".6" style="stop-color:var(--signal);stop-opacity:.55"/>'
            '<stop offset=".94" style="stop-color:var(--signal)"/>'
            '<stop offset=".985" style="stop-color:var(--signal);stop-opacity:.7"/>'
            '<stop offset="1" style="stop-color:var(--text);stop-opacity:.25"/></linearGradient></defs>'
            f'<path class="wave-line" d="{d}" style="stroke:url(#{g})"/>'
            f'<path class="wave-pulse" d="{d}" pathLength="1000"/>{dots}</svg>')


def wave_svg(seed: int = 7, quiet: bool = False, tall: bool = False) -> str:
    """A wide signal wave in the logo's style: mostly flat, a few bumps and peaks, and a
    red pulse travelling along it. The tallest peak comes last: the catastrophic case.
    `quiet` draws lower peaks, for the incident hero.

    `tall` is the overview hero: the last peak rises high into the space beside the
    text, and a dot early on the wave is labelled "We might be here". The peaks are not
    in size order (a larger warning, then a tiny blip, then the peak), because the worst
    case need not announce itself. It draws two versions, pinned to the right and bottom
    of the box: a wide one, and a compact one for phones that keeps the labelled dot in
    view; the CSS shows one."""
    if tall:
        base = 390
        wide = [(150, 8, 60), (330, 18, 80), (530, 30, 80), (720, 20, 70),
                (900, 150, 85), (1080, 26, 62), (1322, 362, 112)]
        narrow = [(150, 8, 40), (385, 18, 55), (600, 130, 60), (700, 22, 28), (818, 362, 80)]
        return (_wave("wave wave-wide", 1440, 420, _wave_path(wide, base, 1440),
                      here_marker(330, base - 18, 14, "wave-here", label_dx=-24))
                + _wave("wave wave-narrow", 900, 420, _wave_path(narrow, base, 900),
                        here_marker(385, base - 18, 21, "wave-here", label_dx=-62)))
    rnd = random.Random(seed)
    base = 120
    scale = .5 if quiet else 1.0
    rises = [(150, 8, 60), (330, 18, 80), (530, 30, 80), (720, 20, 70),
             (900, 48, 80), (1080, 36, 70), (1355, 100, 75)]
    rises = [(cx, h * scale * rnd.uniform(.85, 1.15), half) for cx, h, half in rises]
    dot_y = base - rises[1][1]
    return _wave("wave", 1440, 150, _wave_path(rises, base, 1440),
                 f'<circle class="wave-halo" cx="330" cy="{dot_y:.0f}" r="11"/>'
                 f'<circle class="wave-dot" cx="330" cy="{dot_y:.0f}" r="4.5"/>')


def here_marker(x: float, y: float, size: float, cls: str, label_dx: float = 0) -> str:
    """The glowing dot on the wave, labelled "We might be here": today sits early on the
    signal, ahead of the catastrophic peak."""
    k = size / 14
    return (f'<g class="{cls}"><line class="wave-leader" x1="{x}" y1="{y - 9 * k:.0f}" x2="{x}" y2="{y - 34 * k:.0f}"/>'
            f'<text class="wave-label" x="{x + label_dx}" y="{y - 42 * k:.0f}" text-anchor="{"start" if label_dx else "middle"}" style="font-size:{size}px">We might be here</text>'
            f'<circle class="wave-halo" cx="{x}" cy="{y:.0f}" r="{11 * k:.1f}"/>'
            f'<circle class="wave-dot" cx="{x}" cy="{y:.0f}" r="{4.5 * k:.1f}"/></g>')


def head_extras(prefix: str = "") -> str:
    """Favicon, and the light/dark switch, which runs before the page paints."""
    return (f'<link rel="icon" href="{prefix}assets/faultwake-icon.svg?v={ICON_VERSION}" type="image/svg+xml">'
            f'<link rel="icon" href="{prefix}assets/favicon-32.png?v={ICON_VERSION}" sizes="32x32" type="image/png">'
            f'<link rel="apple-touch-icon" href="{prefix}assets/apple-touch-icon.png?v={ICON_VERSION}">'
            f'<script src="{prefix}assets/mode.js"></script>')


# The tab icon's content hash, so browsers drop a cached older icon.
ICON_VERSION = hashlib.sha256(
    (Path(__file__).resolve().parent.parent / "assets" / "faultwake-icon.svg").read_bytes()).hexdigest()[:10]


def site_header(prefix: str = "") -> str:
    """The header shared by every page; `prefix` leads back to the site root."""
    return (
        '<a class="skip" href="#main">Skip to content</a>'
        '<header class="mh"><div class="wrap">'
        f'<a class="mh-brand" href="{prefix}index.html">{logo_svg()}<span class="mh-mark">{escape(SITE_NAME)}</span></a>'
        f'<nav class="mh-nav" aria-label="Site"><a href="{prefix}index.html#incidents">Incidents</a>'
        f'<a href="{prefix}index.html#method">How we check</a>'
        f'<a href="{prefix}about/index.html">About</a></nav>'
        '<button class="mode-toggle" type="button" aria-pressed="false" hidden>'
        '<span class="mode-icon" aria-hidden="true"></span><span class="mode-label">Dark mode</span></button>'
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


# How worrying an incident is for catastrophic and existential risk from advanced AI
# (record field `severity`). The rubric is shown on the overview under How we check.
SEVERITY = {
    1: ("Low", "A narrow failure or a person's misuse of a tool. Little direct bearing on "
               "catastrophic risk; useful mainly as an analogy for oversight or reporting."),
    2: ("Moderate", "An AI system acted against its developers' or users' intent, or misreported "
                    "what it did, through a mechanism (such as specification gaming or acting without "
                    "permission) that could matter far more in more capable systems. Harm was "
                    "limited or contained."),
    3: ("High", "A capable AI system acted autonomously against instructions or oversight, or did "
                "most of the work in a harmful operation, in a way that maps directly onto "
                "loss-of-control or catastrophic-misuse scenarios."),
    4: ("Critical", "An AI system caused, or came close to causing, large-scale or irreversible "
                    "harm, or showed loss-of-control behaviour that safeguards did not contain."),
}


def severity_meter(record: dict, with_state: bool = True) -> str:
    """Four rising bars, like a signal-strength meter, filled in red up to the level,
    with the level's name; never colour alone."""
    sev = record.get("severity")
    if not sev:
        return ""
    level = sev["level"]
    name = SEVERITY[level][0]
    state = ("" if not with_state else
             '<span class="sev-state">draft rating</span>' if record.get("status") != "reviewed"
             else '<span class="sev-state">reviewed</span>')
    bars = "".join(f'<i class="{"on" if k <= level else ""}"></i>' for k in range(1, 5))
    return (f'<span class="sev sev-{level}" title="Severity {level} of 4: {escape(name)}">'
            f'<span class="sev-bars" aria-hidden="true">{bars}</span>'
            f'<span class="sev-name">{escape(name)}<span class="visually-hidden"> severity, level {level} of 4</span></span>'
            f'{state}</span>')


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

# The case page's tabs, on the right. General holds what matters to every reader, Technical
# what someone building technical skills needs; the timeline, verification notes and
# sources concern both, so each is a tab of its own.
GROUPS = (
    ("general", "General", "For every reader",
     (("general", "General overview"), ("relevance", "Why it matters"), ("governance", "Advocacy & governance"))),
    ("technical", "Technical", "For technical readers and those upskilling",
     (("technical", "Technical overview"), ("gaps", "Gaps in safety"), ("research", "Research and where to start"))),
    ("timeline", "Timeline", "", (("timeline", "Timeline"),)),
    ("verification", "Verification", "", (("verification", "Verification"),)),
    ("sources", "Sources", "", (("sources", "Sources"),)),
)


def side_nav(present: set[str]) -> str:
    """The tabs on the right. Without JavaScript they are a plain list of links into the long
    page; case.js turns them into tabs that show one section at a time."""
    items = []
    for g, name, intro, sections in GROUPS:
        sections = [(sid, label) for sid, label in sections if sid in present]
        if not sections:
            continue
        sub = ""
        if g in ("general", "technical"):
            sub = '<ul class="path-sub">' + "".join(
                f'<li><a href="#{sid}">{escape(label)}</a></li>' for sid, label in sections) + "</ul>"
        note = f'<span class="path-note">{escape(intro)}</span>' if intro else ""
        items.append(f'<li class="path" data-group="{g}"><a class="path-tab" href="#{sections[0][0]}">'
                     f'<span class="path-name">{escape(name)}</span>{note}</a>{sub}</li>')
        if g == "technical":
            items.append('<li class="path-rule" aria-hidden="true"></li>')
    return ('<aside class="case-side"><nav class="paths" aria-label="Sections of this case">'
            '<ul class="path-list">' + "".join(items) + "</ul></nav></aside>")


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
    if record.get("severity"):
        glance.append(("Severity", severity_meter(record)
                       + f'<span class="glance-sub">{text(record["severity"]["basis"])} '
                         '<a href="../../index.html#severity">How we rate</a></span>'))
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
    title = escape(record["title"])

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | {escape(SITE_NAME)}</title>{head_extras("../../")}<link rel="stylesheet" href="../../assets/case.css">
<script defer src="../../assets/case.js"></script></head><body class="case-page">
{site_header("../../")}
<main id="main">
{"" if reviewed else review_notice("This case was written from checked sources. Our team will go over "
                                   "its claims and links soon.").replace("#method-link", "../../index.html#method")}
<div class="wrap case-layout"><div class="case-main">
<header class="case-hero">
<p class="crumbs"><a href="../../index.html#incidents">Incidents</a> <span aria-hidden="true">/</span> {text(record["displayDate"])}</p>
<div class="hero-tags">{draft_note}{tags}</div>
<h1>{text(record["title"])}</h1>
{lead}{glance_html}{marks}{basis}
</header>
<div class="case-body">{timeline}{"".join(sections)}{references}</div></div>
{side_nav({sid for sid, _ in bar})}</div>
{next_band("This record links each problem to the research and governance work on it. "
           "Wherever you are, these are good places to start.")}
</main>
{site_footer("../../")}
</body></html>"""

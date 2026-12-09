"""Render a case for docs/cases/<slug>/index.html.

Layout: a contents sidebar on the left; the article in the middle, with the lead,
a Key facts box beside it, the dated timeline, then the five views as sections
(General overview, Technical overview, Technical gaps in safety, Current
technical research, Advocacy & governance), the verification notes and the
numbered references. Claims cite sources as footnote numbers; timeline entries
link straight to their source and show its domain.

The paragraph, label and timeline helpers here are also used by the overview
(scripts/overview_page.py), so both pages mark claims the same way.
"""
import re
import sys
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from incident_timeline import (KINDS, MONTHS, date_key, date_label,  # noqa: E402
                               day_number, sorted_entries)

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
    toc: list[tuple[str, str, list[tuple[str, str]]]] = []  # (id, title, [(sub id, sub title)])
    used_ids: set[str] = set()

    def paragraphs(key, subs, prefix):
        out, last_heading = [], None
        for item in record.get(key) or []:
            heading = item.get("heading")
            if heading and heading != last_heading:
                hid = f"{prefix}-{slugify(heading)}"
                if hid in used_ids:
                    out.append(f'<h3>{text(heading)}</h3>')
                else:
                    used_ids.add(hid)
                    subs.append((hid, heading))
                    out.append(f'<h3 id="{hid}" tabindex="-1">{text(heading)}</h3>')
            last_heading = heading or last_heading
            relation = (f'<span class="relation">{RELATION[item["relation"]]}</span>'
                        if "relation" in item else "")
            out.append(f'<p>{relation}{label_pill(item.get("label"))}{text(item["text"])}'
                       f'{notes.refs(item["sourceIds"])}</p>')
        return "".join(out)

    # Reading order decides the footnote numbers: lead, timeline, sections, references.
    if record.get("lead"):
        lead = '<div class="lead">' + paragraphs("lead", [], "lead") + "</div>"
    else:
        lead = f'<div class="lead"><p>{text(record["summary"])}</p></div>'

    timeline = render_timeline(record)
    for entry in record.get("timeline") or []:
        for source_id in entry["sourceIds"]:
            notes.number(source_id)
    if timeline:
        toc.append(("timeline", "Timeline", []))

    sections = []
    for sid, title, key, subtitle in SECTIONS:
        if not record.get(key):
            continue
        subs: list[tuple[str, str]] = []
        body = paragraphs(key, subs, sid)
        if key == "general" and record.get("uncertainty"):
            subs.append(("uncertainty", "What remains uncertain"))
            body += ('<h3 id="uncertainty" tabindex="-1">What remains uncertain</h3>'
                     + paragraphs("uncertainty", [], "uncertainty"))
        if key == "research":
            if record.get("pathways"):
                subs.append(("pathways", "Where to start"))
                body += ('<h3 id="pathways" class="pathways-h" tabindex="-1">Where to start if you '
                         'want to work on this</h3>' + paragraphs("pathways", [], "pathways"))
            date = record.get("evidenceUpdatedOn") or record.get("reviewedOn")
            if date:
                body += f'<p class="updated">Evidence updated {escape(date)}</p>'
        toc.append((sid, title, subs))
        sections.append(f'<section id="{sid}" class="sec" tabindex="-1"><h2>{escape(title)}</h2>'
                        f'<p class="subtitle">{escape(subtitle)}</p>{body}</section>')

    references = ('<section id="sources" class="sec" tabindex="-1"><h2>References</h2>'
                  f'{notes.reference_list()}</section>')
    toc.append(("sources", "References", []))

    # Contents sidebar
    toc_items = ['<li><a href="#top">(Top)</a></li>']
    for sid, title, subs in toc:
        sub = ("<ol>" + "".join(f'<li><a href="#{hid}">{text(name)}</a></li>' for hid, name in subs)
               + "</ol>") if subs else ""
        toc_items.append(f'<li><a href="#{sid}">{escape(title)}</a>{sub}</li>')
    contents = ('<nav class="toc" aria-label="Contents"><a class="toc-back" href="../../index.html">'
                '← All incidents</a><details class="toc-box" open><summary>Contents</summary>'
                f'<ol>{"".join(toc_items)}</ol></details></nav>')

    # Key facts box: only what the record itself states.
    def row(name, value_html):
        return f'<div class="kf-row"><dt>{escape(name)}</dt><dd>{value_html}</dd></div>'

    def band(name):
        return f'<div class="kf-band">{escape(name)}</div>'

    reviewed = record.get("status") == "reviewed"
    status = (f'Reviewed {escape(record["reviewedOn"])}' if reviewed and record.get("reviewedOn")
              else "Draft, not yet reviewed")
    facts = [band("Incident"), row("Filed under", text(record["displayDate"]))]
    if record.get("eventDate"):
        facts.append(row("Event", text(record["eventDate"])))
    if record.get("disclosureDate"):
        facts.append(row("Disclosed", text(record["disclosureDate"])))
    facts.append(row("Fields", ", ".join(text(f) for f in record["fields"])))
    entries = record.get("timeline") or []
    counts = [(len(record["sources"]), "sources", "#sources")]
    if entries:
        counts.append((len(entries), "dated entries", "#timeline"))
    if record.get("verification"):
        counts.append((len(record["verification"]), "verification notes", "#verification"))
    facts.append(band("In the record"))
    facts += [f'<div class="kf-num"><span>{n}</span><a href="{href}">{escape(what)}</a></div>'
              for n, what, href in counts]
    marked = {}
    for value in record.values():
        if isinstance(value, list):
            for item in value:
                if isinstance(item, dict) and item.get("label") in LABELS:
                    marked[item["label"]] = marked.get(item["label"], 0) + 1
    if marked:
        facts.append(band("Claims marked"))
        facts += [f'<div class="kf-num"><span>{marked[k]}</span>{label_pill(k)}</div>'
                  for k in LABELS if k in marked]
        facts.append(f'<div class="kf-legend">{label_legend()}</div>')
    facts.append(band("Status"))
    facts.append(row("Record", escape(status)))
    if record.get("evidenceUpdatedOn"):
        facts.append(row("Evidence", f'updated {escape(record["evidenceUpdatedOn"])}'))
    key_facts = ('<aside class="facts" aria-labelledby="kf-h"><h2 id="kf-h">Key facts</h2>'
                 f'<dl>{"".join(facts)}</dl></aside>')

    draft_note = ""
    if not reviewed:
        todos = count_todos(record)
        draft_note = '<span class="draft-note">Draft, not yet reviewed' + (
            f' · {todos} open TODO{"s" if todos != 1 else ""} {todo_mark("unfinished")}'
            if todos else "") + "</span>"
    tags = "".join(f'<span class="tag">{text(f)}</span>' for f in record["fields"])
    basis = f'<p class="basis">{text(record["dateBasis"])}</p>' if record.get("dateBasis") else ""
    title = escape(record["title"])

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | MAISSI Incident Database</title><link rel="stylesheet" href="../../assets/case.css">
<script defer src="../../assets/case.js"></script></head><body class="case-page">
<header class="topbar"><a class="brand" href="../../index.html">AI Incident Database <span>/ incidents</span></a></header>
<div class="case-layout">{contents}
<main class="article" id="top" tabindex="-1">
<header class="article-head"><p class="head-meta">{draft_note}<span class="tags">{tags}</span></p>
<h1>{text(record["title"])}</h1><p class="head-date">{text(record["displayDate"])}</p></header>
{lead}{key_facts}<div class="article-basis">{basis}</div>{timeline}{"".join(sections)}{references}</main></div>
<footer class="page-foot"><a href="../../impressum/">Impressum</a> · <a href="../../index.html">All incidents</a></footer>
</body></html>"""

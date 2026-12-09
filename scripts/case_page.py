"""Render a case for docs/cases/<slug>/index.html.

The paragraph, citation, label and timeline helpers here are also used by the
overview (scripts/overview_page.py), so both pages mark claims the same way.
"""
import re
import sys
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from incident_timeline import KINDS, date_key, entry_label, sorted_entries  # noqa: E402


# (anchor id, heading, subtitle)
GENERAL = ("general", "What happened", None)
# Below What happened, the other sections sit in tabs (assets/case.js):
# (panel id, tab label, sections in the panel). Without JavaScript they stay stacked.
TABS = (
    ("panel-technical", "Technical", (
        ("technical", "Technical analysis", "Why it happened"),
        ("gaps", "Technical gaps in safety", "What was missing"),
        ("research", "Current technical research", "What research has found"),
    )),
    ("panel-governance", "Advocacy & governance", (
        ("governance", "Advocacy & governance", "What can be done"),
    )),
)
SECTIONS = (GENERAL,) + tuple(sec for _, _, secs in TABS for sec in secs)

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
            f'<ul>{items}<li>A paragraph without a mark is sourced as cited beneath it and '
            'carries any caveat in its own wording.</li></ul></details>')


def kind_pill(kind) -> str:
    if kind not in KINDS:
        return ""
    return (f'<span class="kind kind-{kind}" title="{escape(KIND_NOTES[kind])}">'
            f'{escape(KINDS[kind])}</span> ')


def make_citation(record):
    """Return citation(source_id) -> link HTML for one record's sources."""
    sources = {source["id"]: source for source in record["sources"]}

    def citation(source_id):
        source = sources[source_id]
        if source["url"] == PLACEHOLDER:
            return f'{text(source["title"])} {todo_mark("link not checked yet")}'
        url = urlsplit(source["url"])
        if url.scheme not in {"https", "http"} or not url.netloc:
            raise ValueError(f"Invalid source URL for {source_id}")
        return f'<a href="{escape(source["url"])}">{text(source["title"])}</a>'

    return citation


RELATION = {"direct": "Direct follow-up", "related": "Related research"}


def render_paragraph(item, citation, heading_tag="h3") -> str:
    """One paragraph: optional subheading, verification label, text, then its sources."""
    links = [citation(source_id) for source_id in item["sourceIds"]]
    heading = (f'<{heading_tag} class="para-heading">{text(item["heading"])}</{heading_tag}>'
               if item.get("heading") else "")
    relation = (f'<strong class="relation">{RELATION[item["relation"]]}</strong>'
                if "relation" in item else "")
    citations = '<small class="cites">' + ' · '.join(links) + '</small>' if links else ""
    return (f'{heading}{relation}<p>{label_pill(item.get("label"))}'
            f'{text(item["text"])}{citations}</p>')


def timeline_item(entry, citation, anchor=False) -> str:
    machine = entry["date"] + ("Z" if "T" in entry["date"] else "")  # times are UTC
    kind = entry.get("kind")
    ids = entry["sourceIds"]
    cites = (' <small class="itl-cite">' + " · ".join(citation(i) for i in ids) + "</small>"
             if ids else "")
    classes = "itl-event" + (" itl-anchor" if anchor else "") + (f" itl-{kind}" if kind else "")
    return (f'<li class="{classes}">'
            f'<time class="itl-date" datetime="{escape(machine)}">{text(entry_label(entry))}</time>'
            f'<p class="itl-text">{kind_pill(kind)}{text(entry["text"])}{cites}</p></li>')


def anchor_index(record, entries) -> int:
    """Index of the first entry on the record's sortDate (the date it is filed under); -1 if none."""
    sort_day = date_key(record["sortDate"])[:3]
    return next((i for i, x in enumerate(entries) if date_key(x["date"])[:3] == sort_day), -1)


def render_timeline(record, citation) -> str:
    """Key dates on a vertical line, oldest first; "" when the record has none.

    The first entry on the record's sortDate (the date the incident is filed
    under) gets the larger, filled dot. Later research and wider context are
    folded away below the incident's own dates.
    """
    entries = sorted_entries(record)
    if not entries:
        return ""
    anchor = anchor_index(record, entries)
    main, extra = [], []
    for i, entry in enumerate(entries):
        folded = entry.get("kind") in ("research", "context") and i != anchor
        (extra if folded else main).append(timeline_item(entry, citation, i == anchor))
    kinds = [k for k in KINDS if any(x.get("kind") == k for x in entries)]
    legend = ('<p class="kind-legend">' + " ".join(
        f'{kind_pill(k)}<span class="kind-note">{escape(KIND_NOTES[k])}</span>' for k in kinds)
        + "</p>") if kinds else ""
    more = (f'<details class="itl-more"><summary>Later research and wider context '
            f'({len(extra)} dates)</summary><ol class="itl">{"".join(extra)}</ol></details>'
            if extra else "")
    return ('<section id="timeline" class="incident-timeline" aria-labelledby="timeline-h">'
            f'<h2 id="timeline-h">Timeline</h2>{legend}'
            f'<ol class="itl">{"".join(main)}</ol>{more}</section>')


def render_case(record) -> str:
    citation = make_citation(record)

    def paragraphs(key):
        return "".join(render_paragraph(item, citation) for item in record.get(key) or [])

    def section(key, title, subtitle):
        body = paragraphs(key)
        if key == "general" and record.get("uncertainty"):
            body += '<h3 id="uncertainty">What remains uncertain</h3>' + paragraphs("uncertainty")
        if key == "research":
            if record.get("pathways"):
                body += ('<h3 id="pathways" class="pathways-h">Where to start if you want to work '
                         'on this</h3>' + paragraphs("pathways"))
            date = record.get("evidenceUpdatedOn") or record.get("reviewedOn")
            if date:
                body += f'<small>Evidence updated {escape(date)}</small>'
        sub = f'<p class="subtitle">{escape(subtitle)}</p>' if subtitle else ""
        return f'<section id="{key}" tabindex="-1"><h2>{escape(title)}</h2>{sub}{body}</section>'

    timeline = render_timeline(record, citation)

    # The opening under the title: the cited `lead` if present, otherwise `summary`.
    if record.get("lead"):
        opening = '<div class="lead">' + paragraphs("lead") + "</div>"
    else:
        opening = f'<p class="summary">{text(record["summary"])}</p>'

    relevance = ""
    if record.get("relevance"):
        relevance = ('<section id="relevance" tabindex="-1"><h2>Why it matters for AI safety</h2>'
                     '<p class="subtitle">What this case is evidence of, and what it is not</p>'
                     + paragraphs("relevance") + "</section>")
    verification = ""
    if record.get("verification"):
        verification = ('<section id="verification" tabindex="-1"><h2>Verification notes</h2>'
                        '<p class="subtitle">How this record was checked and what could not be</p>'
                        + paragraphs("verification") + "</section>")
    source_list = ('<section id="sources" tabindex="-1"><h2>Sources</h2><ol class="source-list">'
                   + "".join(f'<li>{citation(source["id"])}</li>' for source in record["sources"])
                   + "</ol></section>")

    present = [key for key, _, _ in SECTIONS if record.get(key)]
    nav_items = ((("timeline", "Timeline"),) if timeline else ()) \
        + ((("relevance", "Why it matters"),) if relevance else ()) \
        + tuple((key, title) for key, title, _ in SECTIONS if key in present) \
        + ((("verification", "Verification notes"),) if verification else ()) \
        + (("sources", "Sources"),)
    nav = "".join(f'<a href="#{key}">{escape(title)}</a>' for key, title in nav_items)
    tabs = "".join(
        f'<div class="tab-panel" id="{panel_id}" data-tab="{escape(label)}">'
        + "".join(section(*sec) for sec in secs if record.get(sec[0])) + "</div>"
        for panel_id, label, secs in TABS)
    has_labels = any(item.get("label") for key in record for item in
                     (record[key] if isinstance(record[key], list) else [])
                     if isinstance(item, dict))

    draft_note = ""
    if record.get("status") != "reviewed":
        todos = count_todos(record)
        draft_note = '<p class="draft-note">Draft, not yet reviewed' + (
            f' · {todos} open TODO{"s" if todos != 1 else ""} {todo_mark("unfinished")}'
            if todos else "") + "</p>"

    title = escape(record["title"])
    fields = " · ".join(map(text, record["fields"]))
    # The event and its disclosure, named separately (record fields eventDate, disclosureDate).
    date_facts = ""
    if record.get("eventDate") or record.get("disclosureDate"):
        date_facts = ('<dl class="date-facts">'
                      f'<div><dt>Event</dt><dd>{text(record.get("eventDate") or "Not stated in the record")}</dd></div>'
                      f'<div><dt>Disclosed</dt><dd>{text(record.get("disclosureDate") or "Not stated in the record")}</dd></div></dl>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | MAISSI Incident Database</title><link rel="stylesheet" href="../../assets/case.css">
<script defer src="../../assets/case.js"></script></head><body><main>
<a href="../../index.html">← Incident timeline</a><header>{draft_note}<p>{text(record["displayDate"])}</p>
<h1>{text(record["title"])}</h1>{opening}
<p>{fields}</p>{date_facts}<small>{text(record.get("dateBasis") or "")}</small>{label_legend() if has_labels else ""}</header>
<nav aria-label="Case sections">{nav}</nav>{timeline}{relevance}{section(*GENERAL)}
<div class="case-tabs" data-case-tabs="Case details">{tabs}</div>{verification}{source_list}</main>
<footer><a href="../../impressum/">Impressum</a> · <a href="../../index.html">All incidents</a></footer>
</body></html>"""

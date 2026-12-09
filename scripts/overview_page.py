"""Render the overview (index.html): filters, a shared timeline and a detail panel per incident.

    def render_overview(records: list[dict], site: dict, page) -> str

`records` are the published records, newest first; `page` is build.page. Everything is
rendered here as plain HTML, so the page reads top to bottom without JavaScript.
assets/overview.js then turns it into a list with one open detail panel, filters by
tag and search, and keeps the selection in the URL (`?tags=…#i=<slug>`).

The timeline keeps the event and its disclosure apart: they are separate timeline
entries (`kind`), drawn with different marks and named separately on every card.
"""
from __future__ import annotations

import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from case_page import (KIND_NOTES, anchor_index, kind_pill, label_legend,  # noqa: E402
                       make_citation, render_paragraph, text, timeline_list)
from incident_timeline import (KINDS, date_key, day_number, entry_label,  # noqa: E402
                               sorted_entries)

# The five views of an entry: (tab label, record list, anchor on the case page).
VIEWS = (
    ("General overview", "general", "general"),
    ("Technical overview", "technical", "technical"),
    ("Technical gaps in safety", "gaps", "gaps"),
    ("Current technical research", "research", "research"),
    ("Advocacy & governance", "governance", "governance"),
)
EXCERPT = 2        # paragraphs of each view shown on the overview
KEY_DATES = 7      # dated entries shown in a detail panel
MARK_ORDER = ("context", "research", "response", "disclosure", "event")  # drawn back to front


def slug_id(record: dict) -> str:
    return "i-" + record["slug"]


def key_dates(record: dict) -> tuple[str, str] | None:
    """(event, disclosure) as the record states them, or None when it states neither.

    The record names both in its own words (`eventDate`, `disclosureDate`), so an
    undated event reads "Not dated" instead of borrowing the disclosure date.
    """
    if not (record.get("eventDate") or record.get("disclosureDate")):
        return None
    return (record.get("eventDate") or "Not stated in the record",
            record.get("disclosureDate") or "Not stated in the record")


def date_facts(record: dict) -> str:
    """Event and disclosure, named separately; "" when the record states neither."""
    dates = key_dates(record)
    if not dates:
        return ""
    return (f'<dl class="date-facts"><div><dt>Event</dt><dd>{text(dates[0])}</dd></div>'
            f'<div><dt>Disclosed</dt><dd>{text(dates[1])}</dd></div></dl>')


def card_dates(record: dict) -> str:
    """The same two dates on a list card (inline elements only: the card is a link)."""
    dates = key_dates(record)
    if not dates:
        return ""
    return (f'<span class="card-dates"><span><b>Event</b> {text(dates[0])}</span>'
            f'<span><b>Disclosed</b> {text(dates[1])}</span></span>')


# --------------------------------------------------------------------------
# The shared timeline: one lane per incident on a common time axis
# --------------------------------------------------------------------------

OWN_KINDS = ("event", "disclosure", "response")  # the incident's own dates


def axis_range(records: list[dict]) -> tuple[float, float, int, int]:
    """The axis runs from the first year with an incident's own date to the last year with any."""
    own = [date_key(x["date"])[0] for r in records for x in r.get("timeline") or []
           if x.get("kind") in OWN_KINDS]
    filed = [date_key(r["sortDate"])[0] for r in records]
    every = [date_key(x["date"])[0] for r in records for x in r.get("timeline") or []]
    first, last = min(own + filed), max(every + filed)
    return day_number(f"{first}-01-01"), day_number(f"{last + 1}-01-01"), first, last


def render_lanes(records: list[dict]) -> str:
    if not records:
        return ""
    start, end, first, last = axis_range(records)

    def pos(value: str) -> str:
        return f"{(day_number(value) - start) / (end - start) * 100:.2f}%"

    ticks = "".join(
        f'<span class="tl-year" style="left:{pos(f"{y}-01-01")}">{y}</span>'
        for y in range(first, last + 1))
    grid = "".join(f'<span class="tl-grid" style="left:{pos(f"{y}-01-01")}"></span>'
                   for y in range(first, last + 2))

    lanes = []
    for r in records:  # same order as the list: newest first
        entries = sorted_entries(r)
        marks = []
        for kind in MARK_ORDER + (None,):
            for x in entries:
                if x.get("kind") != kind or day_number(x["date"]) < start:
                    continue
                name = KINDS.get(kind, "Date")
                tip = f"{name}, {entry_label(x)}: {x['text']}"
                marks.append(f'<span class="tl-mark tl-{kind or "plain"}" style="left:{pos(x["date"])}"'
                             f' title="{escape(tip)}"></span>')
        if not entries:  # no timeline yet: mark the date the record is filed under
            marks.append(f'<span class="tl-mark tl-plain" style="left:{pos(r["sortDate"])}"'
                         f' title="{escape("Filed under " + r["displayDate"])}"></span>')
        own = [x for x in entries if x.get("kind") in OWN_KINDS]
        span = ""
        if len(own) > 1:
            a, b = day_number(own[0]["date"]), day_number(own[-1]["date"])
            span = (f'<span class="tl-span" style="left:{(a - start) / (end - start) * 100:.2f}%;'
                    f'width:{(b - a) / (end - start) * 100:.2f}%"></span>')
        stated = key_dates(r)
        dates = (f"Event: {stated[0]}. Disclosed: {stated[1]}." if stated
                 else f"Filed under {r['displayDate']}.")
        lanes.append(
            f'<li class="tl-lane" data-slug="{escape(r["slug"])}">'
            f'<a class="tl-name" href="#{slug_id(r)}">{text(r["title"])}'
            f'<span class="tl-dates">{text(dates)}</span></a>'
            f'<span class="tl-track" aria-hidden="true">{grid}{span}{"".join(marks)}</span></li>')

    used = [k for k in KINDS if any(x.get("kind") == k for r in records
                                    for x in r.get("timeline") or [])]
    legend = "".join(
        f'<li><span class="tl-mark tl-{k} tl-key" aria-hidden="true"></span>'
        f'<span><strong>{escape(KINDS[k])}</strong> {escape(KIND_NOTES[k])}</span></li>' for k in used)
    return (
        '<section class="tl" aria-labelledby="tl-h"><div class="tl-head">'
        '<h2 id="tl-h">Timeline</h2>'
        '<p class="tl-note">Each row is one incident, in the same order as the list. The event and its '
        'disclosure are separate marks, because they are often days or months apart and are '
        'rarely reported by the same party. Research and context from before '
        f'{first} are on each incident\'s own page. Select a row to open the incident.</p></div>'
        f'<ul class="tl-legend">{legend}</ul>'
        f'<div class="tl-scroll"><div class="tl-axis" aria-hidden="true"><span class="tl-name"></span>'
        f'<span class="tl-track tl-years">{ticks}</span></div>'
        f'<ol class="tl-lanes">{"".join(lanes)}</ol></div></section>')


# --------------------------------------------------------------------------
# The list and the detail panels
# --------------------------------------------------------------------------

def render_card(r: dict, published_status: str) -> str:
    draft = "" if r["status"] == published_status else '<span class="card-status">Draft</span>'
    tags = "".join(f'<span class="tag">{text(f)}</span>' for f in r["fields"])
    return (
        f'<li class="row" data-slug="{escape(r["slug"])}" data-sort="{escape(r["sortDate"])}"'
        f' data-tags="{escape("|".join(r["fields"]))}">'
        f'<a class="card" href="#{slug_id(r)}">'
        f'<time class="card-date" datetime="{escape(r["sortDate"])}">{text(r["displayDate"])}</time>'
        f'<span class="card-title">{text(r["title"])}</span>'
        f'<span class="card-summary">{text(r["summary"])}</span>'
        f'{card_dates(r)}'
        f'<span class="tags">{tags}</span>{draft}</a></li>')


def render_detail(r: dict, published_status: str) -> str:
    citation = make_citation(r)
    case = f'cases/{escape(r["slug"])}/'

    def excerpt(key: str, anchor: str, count: int = EXCERPT, headings: bool = True) -> str:
        items = r.get(key) or []
        if not headings:
            items = [{k: v for k, v in item.items() if k != "heading"} for item in items]
        body = "".join(render_paragraph(item, citation, "h4") for item in items[:count])
        rest = len(items) - count
        more = (f'<a class="more" href="{case}#{anchor}">Read the full view'
                + (f' ({rest} more paragraph{"s" if rest != 1 else ""})' if rest > 0 else "")
                + '</a>')
        return body + f'<p class="more-line">{more}</p>'

    if r.get("lead"):
        opening = '<div class="lead">' + "".join(
            render_paragraph(item, citation, "h4") for item in r["lead"]) + "</div>"
    else:
        opening = f'<p class="summary">{text(r["summary"])}</p>'

    relevance = ""
    if r.get("relevance"):
        relevance = ('<section class="why"><h3>Why it matters for AI safety</h3>'
                     + excerpt("relevance", "relevance", 1, headings=False) + "</section>")

    views = []
    for label, key, anchor in VIEWS:
        if r.get(key):
            body = excerpt(key, anchor)
        else:
            body = '<p class="missing">This view has not been written for this record yet.</p>'
        views.append(f'<section class="view" data-view="{escape(label)}">'
                     f'<h3>{escape(label)}</h3>{body}</section>')

    # Key dates: the incident's own entries first (event, disclosure, response), oldest first.
    entries = sorted_entries(r)
    anchor = anchor_index(r, entries)
    own = [(i, x) for i, x in enumerate(entries)
           if x.get("kind") not in ("research", "context") or i == anchor]
    # A window around the date the record is filed under, so the event, its disclosure and
    # the first responses are in view even when a long run-up precedes them.
    at = next((n for n, (i, _) in enumerate(own) if i == anchor), 0)
    first = max(0, min(at - 2, len(own) - KEY_DATES))
    shown = own[first:first + KEY_DATES]
    dates = ""
    if shown:
        sources = {source["id"]: source for source in r["sources"]}
        items = timeline_list(shown, sources, anchor)
        rest = len(entries) - len(shown)
        more = (f'<p class="more-line"><a class="more" href="{case}#timeline">Full timeline'
                + (f' ({rest} more date{"s" if rest != 1 else ""})' if rest > 0 else "")
                + '</a></p>')
        dates = f'<section class="key-dates"><h3>Key dates</h3>{items}{more}</section>'

    counts = [f'<a href="{case}#sources">{len(r["sources"])} sources</a>']
    if r.get("verification"):
        n = len(r["verification"])
        counts.append(f'<a href="{case}#verification">{n} verification note{"s" if n != 1 else ""}</a>')
    if r.get("pathways"):
        counts.append(f'<a href="{case}#pathways">Where to start working on this</a>')
    draft = ("" if r["status"] == published_status else
             '<p class="draft-note">Draft, not yet reviewed</p>')
    basis = f'<p class="basis">{text(r["dateBasis"])}</p>' if r.get("dateBasis") else ""
    tags = "".join(f'<span class="tag">{text(f)}</span>' for f in r["fields"])

    return (
        f'<article class="detail" id="{slug_id(r)}" data-slug="{escape(r["slug"])}" tabindex="-1">'
        f'<header>{draft}<p class="detail-date">{text(r["displayDate"])}</p>'
        f'<h2>{text(r["title"])}</h2><p class="tags">{tags}</p>'
        f'{date_facts(r)}{basis}</header>'
        f'{opening}{relevance}'
        f'<div class="views" data-views="The five views">{"".join(views)}</div>'
        f'{dates}'
        f'<p class="detail-foot">{" · ".join(counts)}</p>'
        f'<p><a class="open-case" href="{case}">Open the full entry</a></p>'
        '</article>')


def render_overview(records: list[dict], site: dict, page, published_status: str = "reviewed") -> str:
    title = site.get("siteTitle", "AI Incident Database")
    tagline = site.get("tagline", "Documented AI incidents, newest first.")
    n = len(records)
    drafts = sum(r["status"] != published_status for r in records)

    counts: dict[str, int] = {}
    for r in records:
        for f in r["fields"]:
            counts[f] = counts.get(f, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    fold = len(ranked) > 10  # many tags: those used once sit behind "More tags"
    chips = "".join(
        f'<button type="button" class="chip{" chip-rare" if fold and count == 1 else ""}"'
        f' data-tag="{escape(tag)}" aria-pressed="false">'
        f'{text(tag)} <span class="chip-n">{count}</span></button>'
        for tag, count in ranked)
    rare = sum(1 for _, count in ranked if count == 1) if fold else 0
    if rare:
        chips += (f'<button type="button" class="chip-more" id="more-tags" aria-expanded="false">'
                  f'More tags ({rare})</button>')

    parts = [
        f'<header class="site-header"><h1>{escape(title)}</h1>'
        f'<p class="lede">{escape(tagline)}</p>'
        f'<p class="site-facts"><span id="shown-count">{n}</span> of {n} incident{"s" if n != 1 else ""}'
        + (f' · {drafts} still in draft' if drafts else "")
        + ' · every claim links to its source · event and disclosure dates kept apart</p>'
        f'{label_legend()}</header>']
    if not records:
        parts.append('<main class="overview"><p class="empty">No reviewed records yet.</p></main>')
        return page(title, "\n".join(parts), "", ["overview.css"], [])

    parts.append(
        '<section class="controls" aria-label="Filter incidents">'
        '<label class="search"><span>Search</span>'
        '<input type="search" id="q" placeholder="Title, summary or tag" autocomplete="off"></label>'
        '<div class="chips" role="group" aria-label="Tags">'
        f'<button type="button" class="chip chip-all" data-tag="" aria-pressed="true">All <span class="chip-n">{n}</span></button>'
        f'{chips}</div>'
        '<label class="sort"><span>Order</span><select id="sort">'
        '<option value="new">Newest first</option><option value="old">Oldest first</option>'
        '</select></label></section>')
    parts.append(render_lanes(records))
    parts.append(
        '<main class="overview"><div class="list-col"><h2 class="col-h">Incidents</h2>'
        f'<ol class="rows">{"".join(render_card(r, published_status) for r in records)}</ol>'
        '<p class="empty" id="no-match" hidden>No incident matches these filters.</p></div>'
        '<div class="detail-col">'
        f'{"".join(render_detail(r, published_status) for r in records)}</div></main>')
    return page(title, "\n".join(parts), "", ["overview.css"], ["overview.js"])

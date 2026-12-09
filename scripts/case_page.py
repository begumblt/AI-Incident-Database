"""Render a case for docs/cases/<slug>/index.html."""
import re
from html import escape
from urllib.parse import urlsplit


# (anchor id, heading, subtitle)
GENERAL = ("general", "What happened", None)
# Below What happened, the other sections sit in tabs (assets/case.js):
# (panel id, tab label, sections in the panel). Without JavaScript they stay stacked.
TABS = (
    ("panel-technical", "Technical", (
        ("technical", "Technical analysis", "Why it happened"),
        ("research", "Current technical research", "What research has found"),
    )),
    ("panel-governance", "Advocacy & governance", (
        ("governance", "Advocacy & governance", "What can be done"),
    )),
)
SECTIONS = (GENERAL,) + tuple(sec for _, _, secs in TABS for sec in secs)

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


# The incident's key dates (record field `timeline`; build.py validates it).
# A date is YYYY, YYYY-MM, YYYY-MM-DD or YYYY-MM-DDTHH:MM (UTC).
TIMELINE_DATE_RE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2})(?:T(\d{2}):(\d{2}))?)?)?$")
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")


def timeline_key(value: str) -> tuple:
    """'2025' -> (2025, 0, 0, 0, 0); '2026-02-11T00:33' -> (2026, 2, 11, 0, 33)."""
    return tuple(int(g) if g else 0 for g in TIMELINE_DATE_RE.match(value).groups())


def timeline_label(value: str) -> str:
    """'18 July 2025', 'July 2025', '2025' or '11 February 2026, 00:33 UTC'."""
    y, mo, d, h, mi = TIMELINE_DATE_RE.match(value).groups()
    if not mo:
        return y
    label = f"{MONTHS[int(mo) - 1]} {y}"
    if d:
        label = f"{int(d)} {label}"
    if h:
        label += f", {h}:{mi} UTC"
    return label


def render_timeline(record, cite) -> str:
    """Key dates on a vertical line, oldest first; "" when the record has none.

    The first entry on the record's sortDate (the date the incident is filed
    under) gets the larger, filled dot.
    """
    entries = record.get("timeline") or []
    if not entries:
        return ""
    sort_day = (record["sortDate"].split("-") + ["0", "0"])[:3]
    sort_day = tuple(int(x) for x in sort_day)
    items, anchored = [], False
    for entry in sorted(entries, key=lambda x: timeline_key(x["date"])):  # stable for ties
        anchor = not anchored and timeline_key(entry["date"])[:3] == sort_day
        anchored = anchored or anchor
        label = entry.get("displayDate") or timeline_label(entry["date"])
        machine = entry["date"] + ("Z" if "T" in entry["date"] else "")  # times are UTC
        items.append(
            f'<li class="itl-event{" itl-anchor" if anchor else ""}">'
            f'<time class="itl-date" datetime="{escape(machine)}">{text(label)}</time>'
            f'<p class="itl-text">{text(entry["text"])}{cite(entry["sourceIds"])}</p></li>')
    return ('<section id="timeline" class="incident-timeline" aria-labelledby="timeline-h">'
            '<h2 id="timeline-h">Timeline</h2>'
            f'<ol class="itl">{"".join(items)}</ol></section>')


def render_case(record) -> str:
    sources = {source["id"]: source for source in record["sources"]}

    def citation(source_id):
        source = sources[source_id]
        if source["url"] == PLACEHOLDER:
            return f'{text(source["title"])} {todo_mark("link not checked yet")}'
        url = urlsplit(source["url"])
        if url.scheme not in {"https", "http"} or not url.netloc:
            raise ValueError(f"Invalid source URL for {source_id}")
        return f'<a href="{escape(source["url"])}">{text(source["title"])}</a>'

    def paragraph(item):
        links = [citation(source_id) for source_id in item["sourceIds"]]
        relation = {"direct": "Direct follow-up", "related": "Related research"}
        label = f'<strong>{relation[item["relation"]]}</strong>' if "relation" in item else ""
        citations = '<small>' + ' · '.join(links) + '</small>' if links else ""
        return f'{label}<p>{text(item["text"])}{citations}</p>'

    def section(key, title, subtitle):
        body = "".join(paragraph(item) for item in record[key])
        if key == "general" and record["uncertainty"]:
            body += "<h3>What remains uncertain</h3>"
            body += "".join(paragraph(item) for item in record["uncertainty"])
        if key == "research":
            date = record.get("evidenceUpdatedOn") or record.get("reviewedOn")
            if date:
                body += f'<small>Evidence updated {escape(date)}</small>'
        sub = f'<p class="subtitle">{escape(subtitle)}</p>' if subtitle else ""
        return f'<section id="{key}" tabindex="-1"><h2>{escape(title)}</h2>{sub}{body}</section>'

    # The incident's key dates on a vertical line (record field `timeline`).
    timeline = render_timeline(record, lambda ids: (
        ' <small class="itl-cite">' + " · ".join(citation(i) for i in ids) + "</small>"
        if ids else ""))

    # The opening under the title: the cited `lead` if present, otherwise `summary`.
    if record.get("lead"):
        opening = '<div class="lead">' + "".join(paragraph(item) for item in record["lead"]) + "</div>"
    else:
        opening = f'<p class="summary">{text(record["summary"])}</p>'

    nav = "".join(f'<a href="#{key}">{escape(title)}</a>'
                  for key, title in ((("timeline", "Timeline"),) if timeline else ())
                  + tuple((key, title) for key, title, _ in SECTIONS))
    tabs = "".join(
        f'<div class="tab-panel" id="{panel_id}" data-tab="{escape(label)}">'
        + "".join(section(*sec) for sec in secs) + "</div>"
        for panel_id, label, secs in TABS)

    draft_note = ""
    if record.get("status") != "reviewed":
        todos = count_todos(record)
        draft_note = '<p class="draft-note">Draft' + (
            f' · {todos} open TODO{"s" if todos != 1 else ""} {todo_mark("unfinished")}'
            if todos else "") + "</p>"

    title = escape(record["title"])
    fields = " · ".join(map(text, record["fields"]))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | MAISSI Incident Database</title><link rel="stylesheet" href="../../assets/case.css">
<script defer src="../../assets/case.js"></script></head><body><main>
<a href="../../index.html">← Incident timeline</a><header>{draft_note}<p>{text(record["displayDate"])}</p>
<h1>{text(record["title"])}</h1>{opening}
<p>{fields}</p><small>{text(record["dateBasis"])}</small></header>
<nav aria-label="Case sections">{nav}</nav>{timeline}{section(*GENERAL)}
<div class="case-tabs" data-case-tabs="Case details">{tabs}</div></main>
<footer><a href="../../impressum/">Impressum</a> · <a href="../../index.html">All incidents</a></footer>
</body></html>"""

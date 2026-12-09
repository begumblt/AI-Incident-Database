"""Render a case for docs/cases/<slug>/index.html."""
import re
from html import escape
from urllib.parse import urlsplit

try:  # scripts/incident_timeline.py comes from timeline-build; without it, no timeline
    from incident_timeline import render_incident_timeline
except ImportError:
    render_incident_timeline = None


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
    timeline = ""
    if render_incident_timeline and record.get("timeline"):
        timeline = render_incident_timeline(
            record, cite=lambda ids: (' <small class="itl-cite">'
                                      + " · ".join(citation(i) for i in ids) + "</small>")
            if ids else "")
    timeline_css = ('<link rel="stylesheet" href="../../assets/incident-timeline.css">'
                    if timeline else "")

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
<title>{title} | MAISSI Incident Database</title>{timeline_css}<link rel="stylesheet" href="../../assets/case.css">
<script defer src="../../assets/case.js"></script></head><body><main>
<a href="../../index.html">← Incident timeline</a><header>{draft_note}<p>{text(record["displayDate"])}</p>
<h1>{text(record["title"])}</h1>{opening}
<p>{fields}</p><small>{text(record["dateBasis"])}</small></header>
<nav aria-label="Case sections">{nav}</nav>{timeline}{section(*GENERAL)}
<div class="case-tabs" data-case-tabs="Case details">{tabs}</div></main>
<footer><a href="../../impressum/">Impressum</a> · <a href="../../index.html">All incidents</a></footer>
</body></html>"""

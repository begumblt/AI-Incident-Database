"""Render a case for docs/cases/<slug>/index.html."""
from html import escape
from urllib.parse import urlsplit


VIEWS = (
    ("general", "General overview"),
    ("technical", "Technical impact"),
    ("research", "Current technical research"),
    ("governance", "Advocacy & governance"),
)


def render_case(record) -> str:
    sources = {source["id"]: source for source in record["sources"]}

    def paragraph(item):
        links = []
        for source_id in item["sourceIds"]:
            source = sources[source_id]
            url = urlsplit(source["url"])
            if url.scheme not in {"https", "http"} or not url.netloc:
                raise ValueError(f"Invalid source URL for {source_id}")
            links.append(f'<a href="{escape(source["url"])}">{escape(source["title"])}</a>')
        relation = {"direct": "Direct follow-up", "related": "Related research"}
        label = f'<strong>{relation[item["relation"]]}</strong>' if "relation" in item else ""
        citations = '<small>' + ' · '.join(links) + '</small>' if links else ""
        return f'{label}<p>{escape(item["text"])}{citations}</p>'

    nav = []
    sections = []
    for key, title in VIEWS:
        nav.append(f'<a href="#{key}">{escape(title)}</a>')
        body = "".join(paragraph(item) for item in record[key])
        if key == "general":
            body += '<a href="#governance">See the proposal and its evidence →</a>'
            if record["uncertainty"]:
                body += "<h3>What remains uncertain</h3>"
                body += "".join(paragraph(item) for item in record["uncertainty"])
        if key == "research":
            date = record.get("evidenceUpdatedOn") or record.get("reviewedOn")
            if date:
                body += f'<small>Evidence updated {escape(date)}</small>'
        sections.append(f'<section id="{key}" tabindex="-1"><h2>{escape(title)}</h2>{body}</section>')

    title = escape(record["title"])
    fields = " · ".join(map(escape, record["fields"]))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | MAISSI Incident Database</title><link rel="stylesheet" href="../../assets/case.css">
<script defer src="../../assets/case.js"></script></head><body><main>
<a href="../../index.html">← Incident timeline</a><header><p>{escape(record["displayDate"])}</p>
<h1>{title}</h1><p class="summary">{escape(record["summary"])}</p>
<p>{fields}</p><small>{escape(record["dateBasis"])}</small></header>
<nav aria-label="Case sections">{''.join(nav)}</nav>{''.join(sections)}</main></body></html>"""

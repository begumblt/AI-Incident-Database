"""The per-incident timeline: key dates drawn as a vertical line on the case page.

Record field (optional, see SCHEMA.md):

    "timeline": [
      { "date": "2025-07-18", "text": "Customer reports the deletion.", "sourceIds": ["x-post"] },
      { "date": "2026-02-11T00:33", "displayDate": "11 Feb 2026, 00:33 UTC", "text": "…", "sourceIds": [] }
    ]

Shared by build.py (validation, fallback case page) and scripts/case_page.py:

    from incident_timeline import render_incident_timeline
    html = render_incident_timeline(record)   # "" when the record has no timeline

Styles: assets/incident-timeline.css (uses the colour variables from timeline.css,
with fallbacks so it also works on its own).
"""
from __future__ import annotations

import re
from html import escape

from text_marks import text as tx  # escape + mark TODO

STYLESHEET = "incident-timeline.css"
DATE_RE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2})(?:T(\d{2}):(\d{2}))?)?)?$")
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")
ENTRY_FIELDS = {"date", "displayDate", "text", "sourceIds"}


def date_key(value: str) -> tuple[int, int, int, int, int]:
    """'2025' -> (2025, 0, 0, 0, 0); '2026-02-11T00:33' -> (2026, 2, 11, 0, 33)."""
    m = DATE_RE.match(value) if isinstance(value, str) else None
    if not m:
        raise ValueError(f"bad timeline date {value!r}")
    y, mo, d, h, mi = (int(g) if g else 0 for g in m.groups())
    if (mo and not 1 <= mo <= 12) or (d and not 1 <= d <= 31) or h > 23 or mi > 59:
        raise ValueError(f"bad timeline date {value!r}")
    return (y, mo, d, h, mi)


def format_date(value: str) -> str:
    """Readable default label: '18 July 2025', 'July 2025', '2025', '11 February 2026, 00:33 UTC'."""
    m = DATE_RE.match(value)
    y, mo, d, h, mi = m.groups()
    if not mo:
        return y
    out = f"{MONTHS[int(mo) - 1]} {y}"
    if d:
        out = f"{int(d)} {out}"
    if h:
        out += f", {h}:{mi} UTC"
    return out


def validate_timeline(entries, source_ids: set[str], sort_date: str):
    """Return (errors, warnings, unfinished) for a record's timeline field.

    `unfinished` lists TODO findings; the caller decides whether they are errors.
    """
    errors: list[str] = []
    warnings: list[str] = []
    unfinished: list[str] = []
    if entries is None:
        warnings.append("timeline: missing (add the incident's key dates)")
        return errors, warnings, unfinished
    if not isinstance(entries, list):
        return ["timeline: must be a list"], warnings, unfinished
    if not entries:
        warnings.append("timeline: empty (add the incident's key dates)")

    keys = []
    for i, entry in enumerate(entries):
        where = f"timeline[{i}]"
        if not isinstance(entry, dict):
            errors.append(f"{where}: must be an object")
            continue
        extra = set(entry) - ENTRY_FIELDS
        if extra:
            errors.append(f"{where}: unknown field(s) {sorted(extra)}")
        try:
            keys.append(date_key(entry.get("date")))
        except ValueError:
            errors.append(f"{where}.date: must be YYYY, YYYY-MM, YYYY-MM-DD or YYYY-MM-DDTHH:MM (UTC)")
        for f in ("text", "displayDate"):
            value = entry.get(f)
            if value is None and f == "displayDate":
                continue
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{where}.{f}: must be a non-empty string")
            elif "\n" in value or "\r" in value:
                errors.append(f"{where}.{f}: must be a single line")
            elif "TODO" in value:
                unfinished.append(f"{where}.{f}: contains TODO")
        ids = entry.get("sourceIds")
        if not isinstance(ids, list) or not all(isinstance(s, str) for s in ids):
            errors.append(f"{where}.sourceIds: must be a list of strings")
        else:
            errors.extend(f"{where}.sourceIds: unknown source id {s!r}"
                          for s in ids if s not in source_ids)

    if keys and keys != sorted(keys):
        warnings.append("timeline: entries are not in date order (shown sorted)")
    if keys and isinstance(sort_date, str) and not any(
            _same_day(k, sort_date) for k in keys):
        warnings.append(f"timeline: no entry on the record's sortDate {sort_date}")
    return errors, warnings, unfinished


def _same_day(key: tuple, sort_date: str) -> bool:
    try:
        return key[:3] == date_key(sort_date)[:3]
    except ValueError:
        return False


def render_incident_timeline(record: dict, cite=None) -> str:
    """HTML for the record's timeline, or "" when it has none.

    `cite(source_ids) -> str` renders citation links; by default each source
    becomes a numbered link to #src-<id>, matching the fallback case page.
    """
    entries = record.get("timeline") or []
    if not entries:
        return ""
    if cite is None:
        index = {s["id"]: n for n, s in enumerate(record.get("sources", []), 1)}

        def cite(ids):
            return "".join(f' <a class="cite" href="#src-{escape(i)}">[{index[i]}]</a>'
                           for i in ids if i in index)

    ordered = sorted(entries, key=lambda x: date_key(x["date"]))  # stable: ties keep record order
    items = []
    anchored = False  # highlight only the first entry on the record's sortDate
    for entry in ordered:
        anchor = not anchored and _same_day(date_key(entry["date"]), record.get("sortDate", ""))
        anchored = anchored or anchor
        label = entry.get("displayDate") or format_date(entry["date"])
        machine = entry["date"] + ("Z" if "T" in entry["date"] else "")  # times are UTC
        items.append(
            f'<li class="itl-event{" itl-anchor" if anchor else ""}">'
            f'<time class="itl-date" datetime="{escape(machine)}">{tx(label)}</time>'
            f'<p class="itl-text">{tx(entry["text"])}{cite(entry["sourceIds"])}</p></li>')
    return ('<section id="timeline" class="incident-timeline" aria-labelledby="timeline-h">'
            '<h2 id="timeline-h">Timeline</h2>'
            f'<ol class="itl">{"".join(items)}</ol></section>')

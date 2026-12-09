"""Escape record text for HTML and mark unfinished work (TODO) so it stands out in drafts on the
timeline page (cards). Case pages mark TODOs themselves, in scripts/case_page.py.

    from text_marks import text
    text("Finding: TODO: state the result. Limit: …")
    -> 'Finding: <mark class="todo"><span class="todo-tag">TODO</span> state the result.</mark> Limit: …'

A mark runs from "TODO" to the end of its sentence. Reviewed records cannot contain
TODO (the build fails), so marks only ever appear in drafts. Styles: .todo in
assets/timeline.css. Use text() for element content only, never inside attributes.
"""
from __future__ import annotations

import html
import re

PLACEHOLDER = "TODO"
# "TODO", an optional colon, then the note up to the end of its sentence.
TODO_RE = re.compile(r"\bTODO\b:?\s*((?:[^.]|\.(?!\s|$))*\.?)")


def _mark(m: re.Match) -> str:
    note = m.group(1).strip()
    return ('<mark class="todo"><span class="todo-tag">TODO</span>'
            + (f" {note}" if note else "") + "</mark>")


def text(value: object) -> str:
    """HTML-escape `value`, then wrap each TODO note in <mark class="todo">."""
    escaped = html.escape(str(value), quote=True)
    return TODO_RE.sub(_mark, escaped) if PLACEHOLDER in escaped else escaped

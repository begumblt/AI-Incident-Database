"""Render the overview (index.html).

    def render_overview(records: list[dict], site: dict, page, published_status) -> str

`records` are the published records, newest first; `page` is build.page, which adds the
shared header and footer. Parts, top to bottom:

- hero: the site's title and intro (content/site.json) above a full-width signal wave;
- figures: counts taken from the records;
- incidents: a filter by theme and search, then the incidents on a vertical timeline,
  grouped by year, each card naming the event and its disclosure separately and
  linking to the five views of the full record;
- how we check: the four verification labels, the event/disclosure rule and the
  four-level severity rubric;
- a dark band pointing readers to places to start in AI safety.

Everything is plain HTML; assets/overview.js adds filtering and the sort order,
and keeps the chosen themes in the URL (`?tags=…`).
"""
from __future__ import annotations

import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from case_page import LABELS, SEVERITY, next_band, review_notice, severity_meter, text, wave_svg  # noqa: E402
from incident_timeline import date_key  # noqa: E402

# The five views of an entry: (label, anchor on the case page).
VIEWS = (
    ("General overview", "general"),
    ("Technical overview", "technical"),
    ("Technical gaps in safety", "gaps"),
    ("Current technical research", "research"),
    ("Advocacy & governance", "governance"),
)
DEFAULT_TITLE = "Real AI incidents, documented for people who want to fix them"
DEFAULT_INTRO = ("Each record follows one incident from the event to its disclosure. Every claim "
                 "is sourced and marked by how well it is established.")


def date_row(r: dict) -> str:
    """Event and disclosure as the record states them; the filed-under date if it states neither."""
    if not (r.get("eventDate") or r.get("disclosureDate")):
        return f'<dl class="inc-dates"><div><dt>Filed under</dt><dd>{text(r["displayDate"])}</dd></div></dl>'
    return ('<dl class="inc-dates">'
            f'<div><dt>Event</dt><dd>{text(r.get("eventDate") or "Not stated in the record")}</dd></div>'
            f'<div><dt>Disclosed</dt><dd>{text(r.get("disclosureDate") or "Not stated in the record")}</dd></div>'
            '</dl>')


def render_card(r: dict, published_status: str) -> str:
    case = f'cases/{escape(r["slug"])}/'
    draft = "" if r["status"] == published_status else '<span class="draft-note">Soon to be human reviewed</span>'
    tags = "".join(f'<span class="tag">{text(f)}</span>' for f in r["fields"])
    views = "".join(f'<a href="{case}#{anchor}">{escape(label)}</a>'
                    for label, anchor in VIEWS if r.get(anchor))
    return (
        f'<li class="inc" data-slug="{escape(r["slug"])}" data-sort="{escape(r["sortDate"])}"'
        + (f' style="--sev: var(--sev-{r["severity"]["level"]})"' if r.get("severity") else "")
        + f' data-tags="{escape("|".join(r["fields"]))}">'
        f'<p class="inc-when"><time datetime="{escape(r["sortDate"])}">{text(r["displayDate"])}</time></p>'
        '<article class="inc-card">'
        f'<div class="inc-tags">{severity_meter(r)}{draft}{tags}</div>'
        f'<h3><a href="{case}">{text(r["title"])}</a></h3>'
        f'<p class="inc-summary">{text(r["summary"])}</p>'
        f'{date_row(r)}'
        + (f'<nav class="inc-views" aria-label="Views of this incident"><span>Read it as</span>{views}</nav>'
           if views else "")
        + f'<p class="inc-foot"><span>{len(r["sources"])} sources</span>'
          f'<a class="arrow-link" href="{case}">Read the incident <span aria-hidden="true">→</span></a></p>'
        '</article></li>')


def severity_rubric(records: list[dict], published_status: str) -> str:
    """The written scale behind each incident's severity rating, with how many cases sit
    at each level."""
    counts = {k: 0 for k in SEVERITY}
    for r in records:
        if r.get("severity"):
            counts[r["severity"]["level"]] += 1
    rows = "".join(
        f'<li><div class="rubric-head">{severity_meter({"severity": {"level": k}}, with_state=False)}'
        f'<span class="rubric-count">{counts[k]} {"case" if counts[k] == 1 else "cases"}</span></div>'
        f'<p>{escape(meaning)}</p></li>'
        for k, (name, meaning) in SEVERITY.items())
    drafted = any(r["status"] != published_status for r in records if r.get("severity"))
    return ('<div class="rubric" id="severity"><h3>How worrying is it?</h3>'
            '<p class="rubric-intro">Each incident is rated from 1 to 4 for what it tells us about '
            'catastrophic and existential risk from advanced AI. The rating is not a measure of the '
            'harm done to the people involved, which can be serious at any level. Each case states the '
            'reason for its rating.'
            + (' The ratings shown now are drafts by the team, and are checked when each case is reviewed.'
               if drafted else "")
            + f'</p><ol class="rubric-list">{rows}</ol></div>')


def render_overview(records: list[dict], site: dict, page, published_status: str = "reviewed") -> str:
    title = site.get("siteTitle", "Faultwake")
    hero_title = site.get("heroTitle", DEFAULT_TITLE)
    hero_intro = site.get("heroIntro", DEFAULT_INTRO)
    n = len(records)
    drafts = sum(r["status"] != published_status for r in records)

    hero = (
        '<section class="hero"><div class="wrap hero-grid"><div class="hero-copy">'
        f'<p class="hero-kicker">{escape(title)} · <a href="about/index.html">about the project</a></p><h1>{escape(hero_title)}</h1>'
        f'<p class="intro">{escape(hero_intro)}</p>'
        '<p class="hero-actions"><a class="btn btn-primary" href="#incidents">Browse the incidents</a>'
        '<a class="btn btn-secondary" href="#method">How we check</a></p>'
        f'</div></div><div class="hero-wave">{wave_svg()}</div></section>')

    if not records:
        body = hero + ('<main id="main" class="wrap band-tight"><p class="muted">No cases are published yet. They are soon to be human reviewed: our team checks each case&#x27;s claims and links before it appears here.'
                       '</p></main>')
        return page(title, body, "", ["overview.css"], [])

    sources = sum(len(r["sources"]) for r in records)
    dated = sum(len(r.get("timeline") or []) for r in records)
    years = sorted({date_key(r["sortDate"])[0] for r in records})
    span = f"{years[0]}–{years[-1]}" if len(years) > 1 else str(years[0])
    figures = (("incident" if n == 1 else "incidents", n, "documented, newest first"),
               ("sources", sources, "linked from the claims they support"),
               ("dated entries", dated, "events, disclosures and responses"),
               ("years", span, "covered so far"))
    stats = ('<section class="figures" aria-label="The database in numbers"><div class="wrap"><dl class="stats">'
             + "".join(f'<div><dt class="stat">{escape(str(v))}</dt><dd><b>{escape(k)}</b> {escape(note)}</dd></div>'
                       for k, v, note in figures)
             + "</dl>"
             + (f'<p class="draft-line">{"All" if drafts == n else f"{drafts} of"} {n} cases are soon to be human reviewed.</p>' if drafts else "")
             + "</div></section>")

    counts: dict[str, int] = {}
    for r in records:
        for f in r["fields"]:
            counts[f] = counts.get(f, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    fold = len(ranked) > 10
    chips = "".join(
        f'<button type="button" class="chip{" chip-rare" if fold and c == 1 else ""}" data-tag="{escape(t)}"'
        f' aria-pressed="false">{text(t)} <span class="chip-n">{c}</span></button>' for t, c in ranked)
    rare = sum(1 for _, c in ranked if c == 1) if fold else 0
    if rare:
        chips += (f'<button type="button" class="chip-more" id="more-tags" aria-expanded="false">'
                  f'More themes ({rare})</button>')

    groups: list[tuple[int, list[dict]]] = []
    for r in records:
        year = date_key(r["sortDate"])[0]
        if not groups or groups[-1][0] != year:
            groups.append((year, []))
        groups[-1][1].append(r)
    years_html = "".join(
        f'<section class="year" data-year="{year}" aria-labelledby="y{year}">'
        f'<h3 class="year-h" id="y{year}">{year}</h3>'
        f'<ol class="incs">{"".join(render_card(r, published_status) for r in items)}</ol></section>'
        for year, items in groups)

    incidents = (
        '<section class="band" id="incidents" aria-labelledby="inc-h"><div class="wrap">'
        '<div class="sec-head"><h2 id="inc-h">Incidents</h2>'
        '<p class="intro">On a timeline, newest first. Each card keeps the date of the event apart '
        'from the date it became public.</p></div>'
        '<div class="filters" role="search">'
        '<label class="search"><span>Search</span><input type="search" id="q" placeholder="Title, summary or theme" autocomplete="off"></label>'
        '<label class="sort"><span>Order</span><select id="sort"><option value="new">Newest first</option>'
        '<option value="old">Oldest first</option></select></label>'
        f'<div class="chips" role="group" aria-label="Themes"><button type="button" class="chip chip-all" data-tag=""'
        f' aria-pressed="true">All <span class="chip-n">{n}</span></button>{chips}</div>'
        f'<p class="shown" aria-live="polite"><span id="shown-count">{n}</span> of {n} shown</p></div>'
        f'<div class="spine">{years_html}</div>'
        '<p class="empty" id="no-match" hidden>No incident matches these filters.</p>'
        '</div></section>')

    label_cards = "".join(
        f'<div class="method-card"><span class="vlabel vlabel-{k}">{escape(name)}</span>'
        f'<p>{escape(meaning)}</p></div>' for k, (name, meaning) in LABELS.items())
    method = (
        '<section class="band method" id="method" aria-labelledby="method-h"><div class="wrap">'
        '<div class="sec-head"><h2 id="method-h">How we check</h2>'
        '<p class="intro">Credibility comes first. Every claim links to its source, and a claim '
        'is marked when the evidence supports a grade.</p></div>'
        f'<div class="method-grid">{label_cards}</div>'
        '<div class="method-notes">'
        '<p><b>Event and disclosure stay apart.</b> An incident often becomes public days or months '
        'after it happened, and often through someone other than the developer. Each record names '
        'both dates, and says so when the event itself is not dated.</p>'
        '<p><b>Five views of every incident.</b> General overview, Technical overview, Technical gaps '
        'in safety, Current technical research, and Advocacy &amp; governance.</p>'
        '<p><b>Reviewed before publishing.</b> A record is drafted from verified notes and published '
        'only after a person has checked its claims and links. What could not be verified is listed '
        'in its verification notes.</p></div>'
        f'{severity_rubric(records, published_status)}</div></section>')

    band = next_band()
    notice = (review_notice((f"All {n} cases here were" if drafts == n else
                             f"{drafts} of the {n} cases here {'were' if drafts != 1 else 'was'}")
                            + " written from checked sources. Our team will go over each one's "
                            "claims and links soon.")
              .replace("#method-link", "#method") if drafts else "")
    body = f'<main id="main">{notice}{hero}{stats}{incidents}{method}{band}</main>'
    return page(title, body, "", ["overview.css"], ["overview.js"])

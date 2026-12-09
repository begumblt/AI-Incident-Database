# Record schema and rendering contract

Follows the "Shared implementation agreement" on the project page.

One JSON file per incident: `content/incidents/<slug>.json`. The file name must equal `slug`.

```
slug, title, displayDate, sortDate, dateBasis, eventDate, disclosureDate, fields[], summary,
lead[], relevance[], general[], uncertainty[], technical[], gaps[], research[], pathways[],
governance[], verification[], timeline[], sources[], reviewedOn, evidenceUpdatedOn, status
```

## Fields

| Field | Type | Notes |
|---|---|---|
| `slug` | string | `a-z0-9` and hyphens. URL becomes `cases/<slug>/`. Unique. |
| `title` | string | Plain text. |
| `displayDate` | string | Shown exactly as written. Label a disclosure date when that is the anchor, e.g. `"26 April 2025 (moderators' disclosure)"`. |
| `sortDate` | string | Internal sort key: `YYYY`, `YYYY-MM` or `YYYY-MM-DD`. Never displayed. |
| `dateBasis` | string | One line on why the incident is filed under this date and how it was established, e.g. `"Date r/ChangeMyView moderators disclosed the experiment; the AI-generated comments were posted earlier."` Note anything undated or uncertain here. Other key dates belong in `timeline`, not here. |
| `eventDate` | string | Optional; a warning when missing. When the incident itself happened, in the record's own words, e.g. `"2 October 2023, at night (San Francisco time)"`. If the record does not date it, say so: `"Not dated: the record does not say when the tests were run"`. Shown next to `disclosureDate` on the overview and the case page. |
| `disclosureDate` | string | Optional; a warning when missing. When and by whom it became public, e.g. `"16 July 2026 (Hugging Face, naming no company); 21 July 2026 (OpenAI)"`. Never merge it with `eventDate`. |
| `fields` | string[] | Affected research field(s). Shown on the cards and used as the filter tags on the overview, so reuse existing tags where one fits. |
| `summary` | string | One sentence for the timeline card. Shown at the top of the case page only when there is no `lead`. |
| `lead` | paragraph[] | Optional; a warning when missing. The opening under the title of the case page, usually one paragraph of 3–5 cited sentences: what the system did and to whom; the setting (real use or a controlled evaluation); what it was asked to do and how that differs from what it did; who reported it and when. Say "reportedly" or name the reporter when a claim is not independently established. |
| `relevance` | paragraph[] | Optional; a warning when missing. Shown as **Why it matters for AI safety**: what the case is evidence of for loss of control, misalignment or oversight, and its limits as evidence (e.g. a narrow system used as an analogy, misuse and not misalignment, minor harm). |
| `general` | paragraph[] | Shown as **General overview**. The events in order, one step per paragraph, each credited to whoever reported it: the setup, what the system did, how it was noticed, who was affected and how, what people did next. Keep reported claims apart from established facts and say what a source does not establish. End with a plain-language action that points to Advocacy & governance. |
| `uncertainty` | paragraph[] | What is still uncertain. Shown at the end of General overview, as "What remains uncertain". |
| `technical` | paragraph[] | System behaviour, failed assumption, consequences, limits. Expand jargon on first use. |
| `gaps` | paragraph[] | Optional; a warning when missing. Shown as **Technical gaps in safety**. |
| `research` | research item[] | Each item covers method, finding and one limit. |
| `pathways` | paragraph[] | Optional; a warning when missing. Where a newcomer can start on this problem (courses, programmes, reading, organisations). Shown under Current technical research. |
| `governance` | paragraph[] | Actor, decision, action, evidence to request. Mark a MAISSI proposal in its text. |
| `verification` | paragraph[] | Optional; a warning when missing. Shown as **Verification notes**: how the record was checked, which sources could not be opened, which claims rest on one party, which widely repeated claims are overstated. |
| `timeline` | timeline entry[] | Optional. The incident's key dates, drawn as a vertical line on the case page. Include an entry on `sortDate`; it is highlighted. Missing or empty gives a warning. |
| `sources` | source[] | |
| `reviewedOn` | `null` or `YYYY-MM-DD` | Required once `status` is `reviewed`. |
| `evidenceUpdatedOn` | `null` or `YYYY-MM-DD` | Optional. When the research evidence was last checked; shown as "Evidence updated" under Current technical research. Without it, `reviewedOn` is shown. |
| `status` | `"draft"` or `"reviewed"` | Only `reviewed` records are published. A reviewer sets it after checking claims and links. |

### Shapes

```json
// paragraph; label and heading are optional
{ "text": "Plain text, no HTML.", "sourceIds": ["hf"], "label": "established", "heading": "Who was affected" }

// research item
{ "text": "Method … Finding … Limit …", "sourceIds": ["metr"], "relation": "direct" }

// timeline entry: date is YYYY, YYYY-MM, YYYY-MM-DD or YYYY-MM-DDTHH:MM (UTC)
// kind is optional: event, disclosure, response, research or context
{ "date": "2026-02-11T00:33", "displayDate": "11 February 2026, 00:33 UTC", "kind": "event", "text": "Maintainer closes the pull request.", "sourceIds": ["pr"] }

// source
{ "id": "hf", "title": "Hugging Face · affected organisation's disclosure", "url": "https://…" }
```

- Timeline `displayDate` is optional; without it the date is shown as e.g. `18 July 2025` or `11 February 2026, 00:33 UTC`. Entries should be in date order; they are shown sorted.
- Paragraph `label` is the verification label, shown as a small mark before the text. Use it when the evidence supports a grade and leave it out otherwise:
  `established` (a primary source we opened states it, or two independent parties confirm it), `reported` (rests on one party's account), `inferred` (our own reading or proposal), `unverified` (the source could not be opened or the claim could not be confirmed). Do not mix grades in one labelled paragraph.
- Paragraph `heading` is a one-line subheading shown above the paragraph.
- Timeline `kind` says what a dated entry is: `event` (it happened in the incident itself), `disclosure` (someone made it public), `response` (an action taken because of it), `research` (a study or replication), `context` (wider law, policy or events not caused by the incident). The event and its disclosure are always separate entries. The overview draws each kind with its own mark; the case page folds `research` and `context` under the incident's own dates. An entry without `kind` is drawn as a plain date.
- `relation` must be `direct` (direct follow-up) or `related` (related research).
- Every `sourceIds` entry must match a `sources[].id` in the same record. An empty list is allowed for editorial text, such as a MAISSI proposal.
- All text is plain text. The renderer escapes it.
- `TODO` marks unfinished work, in a `url` or inside text. Drafts may contain it; a `reviewed` record that still contains it fails the build.

## Rendering contract (Begüm, `scripts/case_page.py`)

```python
def render_case(record: dict) -> str:  # complete HTML document
```

- The generator calls it once for each published record and writes the result to `docs/cases/<slug>/index.html`.
- Escape all record text (`html.escape`).
- Use **relative links only**, because the site is served from `/AI-Incident-Database/`:
  home `../../`, assets `../../assets/…`, Impressum `../../impressum/`.
- Layout (since December 2026, modelled on the feel of swarms.wiki's incident pages, without its branding or text): a contents sidebar on the left; the article with the title, the `lead` (or `summary`) and a **Key facts** box beside it; then the timeline and the sections in this order, each with its subtitle:
  `relevance` "Why it matters for AI safety", `general` "General overview" (with `uncertainty` at its end), `technical` "Technical overview", `gaps` "Technical gaps in safety", `research` "Current technical research" (with `pathways` at its end), `governance` "Advocacy & governance", `verification` "Verification notes", then **References**. The five views are the user's standard names; a section without content is left out.
- Citations: each paragraph cites its sources as footnote numbers (superscript links to `#ref-N`), numbered in reading order; References lists every source once, with its domain. Timeline entries link their text to their first source and show each source's domain.
- Timeline: oldest first, a date column, a dot per entry in the colour of its `kind`, the kind as a small-capitals label, and "N months later" between far-apart dates. The first entry on `sortDate` gets the ringed dot. `research` and `context` entries fold under "Later research and wider context". A `displayDate` that adds to the date is shown as "Dated in the record as: …". Times are UTC. `build.py` has already validated the entries (`scripts/incident_timeline.py`).
- Key facts holds only what the record states: filed-under date, `eventDate`, `disclosureDate`, fields, counts of sources, dated entries and verification notes, counts of each verification label, status and `evidenceUpdatedOn`.
- Paragraph `heading`s become subheadings and sidebar entries; with JavaScript the sidebar marks the section being read and shows only its subheadings. Mark `TODO` notes in drafts.
- The page must contain the anchor IDs `general`, `technical`, `research` and `governance`, plus a footer link to the Impressum.
- Begüm's assets are `assets/case.css` (also holds the marks shared with the overview: labels, kinds, the dated timeline) and `assets/case.js`. The build copies `assets/` to `docs/assets/`.
- Use the MAIS colour variables (`--bg`, `--surface`, `--border`, `--text`, `--muted`, `--accent`, `--on-accent`, `--accent-soft`) from `assets/tokens.css`, which `timeline.css` and `case.css` both import, so case pages match the timeline. Begüm's case-page theme (teal palette, Georgia headings, type sizes, page layout) stays on the `case-pages` branch only. On `main` and `timeline-build`, `case.css` imports `timeline.css` for the site's own look and adds the case-page structure (sidebar, article, Key facts, timeline, references, TODO marks), scoped to `body.case-page`.
- Everything on the case page is `case_page.py`'s job, with `case.css` and `case.js`. `build.py` loads and validates the records, decides what is published, and writes the files; it stops with an error if `case_page.py` is missing.

## Overview (`scripts/overview_page.py`)

```python
def render_overview(records: list[dict], site: dict, page, published_status) -> str
```

- `build.py` calls it for `index.html`. Assets: `assets/overview.css` (imports `case.css`) and `assets/overview.js`.
- Parts: the tag filter and search; a shared timeline with one row per incident and one mark per timeline entry by `kind`; the incident list; one detail panel per incident with the lead, why it matters, the five views (General overview, Technical overview, Technical gaps in safety, Current technical research, Advocacy & governance; the first paragraphs of each with a link to the full view on the case page) and the key dates around the date the record is filed under.
- Everything is in the HTML, so without JavaScript the panels are stacked and the cards link to them. With JavaScript one panel is open and the state is in the URL: `?tags=Agent%20safety,AI%20control#i=<slug>`.
- Verification labels, kind marks and citations are rendered by the helpers in `case_page.py`, so both pages mark claims the same way.
- Case-page anchors used by the overview's links: `timeline`, `relevance`, `general`, `technical`, `gaps`, `research`, `pathways`, `governance`, `verification`, `sources`.

## Branches

- `main`: the release. `content` and `timeline-build` are merged into it; it is checked out only temporarily, for a merge or a release build.
- `content`: records, research notes and reports (content session).
- `timeline-build`: generator, record format, case-page renderer and styles, timeline page, checks and previews (site session). Case pages use the site style.
- `theme`: `main` with Begüm's case-page theme in `case.css` (teal palette, Georgia headings, her layout), for previewing the whole site in it.
- `case-pages`: Begüm's original branch, merged into `main`; kept on GitHub as history.
- Only regenerate and commit `docs/` on `main`, to avoid conflicts in generated files.

## Commands

```sh
python3 scripts/preview.py                # local preview, reviewed only -> preview/published/; serve, watch, live reload
python3 scripts/draft_preview.py          # local preview with drafts -> preview/drafts/; serve, watch, live reload
python3 scripts/draft_build.py            # build with drafts -> preview/drafts/ and check, once (no server)
                                          # previews: --no-watch, --no-serve, --port N (default: first free from 8000)
python3 scripts/check_record.py content/incidents/<slug>.json  # validate records without building
python3 scripts/build.py                  # release: reviewed records only -> docs/
python3 scripts/check_site.py --expect 10 # links, anchors, count (docs/)
python3 scripts/serve.py                  # serve docs/ at http://localhost:8000/AI-Incident-Database/
```

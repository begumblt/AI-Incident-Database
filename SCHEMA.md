# Record schema and rendering contract

Follows the "Shared implementation agreement" on the project page.

One JSON file per incident: `content/incidents/<slug>.json`. The file name must equal `slug`.

```
slug, title, displayDate, sortDate, dateBasis, fields[], summary, lead[],
general[], uncertainty[], technical[], research[], governance[],
timeline[], sources[], reviewedOn, status
```

## Fields

| Field | Type | Notes |
|---|---|---|
| `slug` | string | `a-z0-9` and hyphens. URL becomes `cases/<slug>/`. Unique. |
| `title` | string | Plain text. |
| `displayDate` | string | Shown exactly as written. Label a disclosure date when that is the anchor, e.g. `"26 April 2025 (moderators' disclosure)"`. |
| `sortDate` | string | Internal sort key: `YYYY`, `YYYY-MM` or `YYYY-MM-DD`. Never displayed. |
| `dateBasis` | string | One line on why the incident is filed under this date and how it was established, e.g. `"Date r/ChangeMyView moderators disclosed the experiment; the AI-generated comments were posted earlier."` Note anything undated or uncertain here. Other key dates belong in `timeline`, not here. |
| `fields` | string[] | Affected research field(s), shown on the timeline card. |
| `summary` | string | One sentence for the timeline card. Shown at the top of the case page only when there is no `lead`. |
| `lead` | paragraph[] | Optional; a warning when missing. The opening under the title of the case page, usually one paragraph of 3–5 cited sentences: what the system did and to whom; the setting (real use or a controlled evaluation); what it was asked to do and how that differs from what it did; who reported it and when. Say "reportedly" or name the reporter when a claim is not independently established. |
| `general` | paragraph[] | Shown as **What happened**. The events in order, one step per paragraph, each credited to whoever reported it: the setup, what the system did, how it was noticed, who was affected and how, what people did next. Keep reported claims apart from established facts and say what a source does not establish. End with a plain-language action that points to Advocacy & governance. |
| `uncertainty` | paragraph[] | What is still uncertain. Shown at the end of What happened. |
| `technical` | paragraph[] | System behaviour, failed assumption, consequences, limits. Expand jargon on first use. |
| `research` | research item[] | Each item covers method, finding and one limit. |
| `governance` | paragraph[] | Actor, decision, action, evidence to request. Mark a MAISSI proposal in its text. |
| `timeline` | timeline entry[] | Optional. The incident's key dates, drawn as a vertical line on the case page. Include an entry on `sortDate`; it is highlighted. Missing or empty gives a warning. |
| `sources` | source[] | |
| `reviewedOn` | `null` or `YYYY-MM-DD` | Required once `status` is `reviewed`. |
| `status` | `"draft"` or `"reviewed"` | Only `reviewed` records are published. A reviewer sets it after checking claims and links. |

### Shapes

```json
// paragraph
{ "text": "Plain text, no HTML.", "sourceIds": ["hf"] }

// research item
{ "text": "Method … Finding … Limit …", "sourceIds": ["metr"], "relation": "direct" }

// timeline entry: date is YYYY, YYYY-MM, YYYY-MM-DD or YYYY-MM-DDTHH:MM (UTC)
{ "date": "2026-02-11T00:33", "displayDate": "11 February 2026, 00:33 UTC", "text": "Maintainer closes the pull request.", "sourceIds": ["pr"] }

// source
{ "id": "hf", "title": "Hugging Face · affected organisation's disclosure", "url": "https://…" }
```

- Timeline `displayDate` is optional; without it the date is shown as e.g. `18 July 2025` or `11 February 2026, 00:33 UTC`. Entries should be in date order; they are shown sorted.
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
- Show `lead` under the title when present, otherwise `summary`. Title the `general` section "What happened". Do not add a link from What happened to Advocacy & governance; title the `technical` section "Technical analysis" (agreed name was "Technical impact"; the `#technical` anchor is unchanged), and give sections these subtitles under their headings: `technical` "Why it happened", `research` "What research has found", `governance` "What can be done".
- Tabs: below What happened, put the other sections in tab panels inside `<div class="case-tabs" data-case-tabs="Case details">`: `<div class="case-tab-panel" id="panel-technical" data-tab="Technical">` holding the `technical` and `research` sections, and `<div class="case-tab-panel" id="panel-governance" data-tab="Advocacy &amp; governance">` holding `governance`. Load `../../assets/case-tabs.css` and `../../assets/case-tabs.js`; the script builds the tab list, and a link to any anchor inside a panel opens that tab. Without JavaScript the panels stay stacked sections. (This replaces the all-sections view switching in `case.js`.)
- The page must contain the anchor IDs `general`, `technical`, `research` and `governance`, plus a footer link to the Impressum.
- Begüm's assets are `assets/case.css` and `assets/case.js`. The build copies `assets/` to `docs/assets/`.
- Use the MAIS colour variables from `assets/timeline.css` (`--bg`, `--surface`, `--border`, `--text`, `--muted`, `--accent`, `--accent-soft`) so case pages match the timeline.
- Timeline: call `render_incident_timeline(record)` from `scripts/incident_timeline.py` and place the result after the header. It returns `""` when the record has no timeline, otherwise a `<section id="timeline">`. Link `../../assets/incident-timeline.css`. Pass `cite=` to render citations in the page's own style.
- Until `case_page.py` exists, `build.py` uses a minimal fallback renderer.

## Branches

- `timeline-build` (Nikola): generator, timeline, checks, Nikola's five records.
- `case-pages` (Begüm): `case_page.py`, `case.css`, `case.js`, Begüm's five records.
- Only regenerate and commit `docs/` on `main` at integration, to avoid conflicts in generated files.

## Commands

```sh
python3 scripts/preview.py                # local preview, reviewed only -> preview/published/; serve, watch, live reload
python3 scripts/draft_preview.py          # local preview with drafts -> preview/drafts/; serve, watch, live reload
python3 scripts/draft_build.py            # build with drafts -> preview/drafts/ and check, once (no server)
                                          # previews: --no-watch, --no-serve, --port N (default: first free from 8000)
python3 scripts/build.py                  # release: reviewed records only -> docs/
python3 scripts/check_site.py --expect 10 # links, anchors, count (docs/)
python3 scripts/serve.py                  # serve docs/ at http://localhost:8000/AI-Incident-Database/
```

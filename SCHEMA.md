# Record schema and rendering contract

Follows the "Shared implementation agreement" on the project page.

One JSON file per incident: `content/incidents/<slug>.json`. The file name must equal `slug`.

```
slug, title, displayDate, sortDate, dateBasis, fields[], summary,
general[], uncertainty[], technical[], research[], governance[],
sources[], reviewedOn, status
```

## Fields

| Field | Type | Notes |
|---|---|---|
| `slug` | string | `a-z0-9` and hyphens. URL becomes `cases/<slug>/`. Unique. |
| `title` | string | Plain text. |
| `displayDate` | string | Shown exactly as written. Label a disclosure date when that is the anchor, e.g. `"26 April 2025 (moderators' disclosure)"`. |
| `sortDate` | string | Internal sort key: `YYYY`, `YYYY-MM` or `YYYY-MM-DD`. Never displayed. |
| `dateBasis` | string | What the date anchors to, plus other key dates such as a later disclosure. |
| `fields` | string[] | Affected research field(s), shown on the timeline card. |
| `summary` | string | One sentence for the card and the top of the case page. |
| `general` | paragraph[] | Who was affected, what happened next. End with a plain-language action that points to Advocacy & governance. |
| `uncertainty` | paragraph[] | What is still uncertain. Shown with General. |
| `technical` | paragraph[] | System behaviour, failed assumption, consequences, limits. Expand jargon on first use. |
| `research` | research item[] | Each item covers method, finding and one limit. |
| `governance` | paragraph[] | Actor, decision, action, evidence to request. Mark a MAISSI proposal in its text. |
| `sources` | source[] | |
| `reviewedOn` | `null` or `YYYY-MM-DD` | Required once `status` is `reviewed`. |
| `status` | `"draft"` or `"reviewed"` | Only `reviewed` records are published. A reviewer sets it after checking claims and links. |

### Shapes

```json
// paragraph
{ "text": "Plain text, no HTML.", "sourceIds": ["hf"] }

// research item
{ "text": "Method … Finding … Limit …", "sourceIds": ["metr"], "relation": "direct" }

// source
{ "id": "hf", "title": "Hugging Face · affected organisation's disclosure", "url": "https://…" }
```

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
- The page must contain the anchor IDs `general`, `technical`, `research` and `governance`, plus a footer link to the Impressum.
- Begüm's assets are `assets/case.css` and `assets/case.js`. The build copies `assets/` to `docs/assets/`.
- Use the MAIS colour variables from `assets/timeline.css` (`--bg`, `--surface`, `--border`, `--text`, `--muted`, `--accent`, `--accent-soft`) so case pages match the timeline.
- Until `case_page.py` exists, `build.py` uses a minimal fallback renderer.

## Branches

- `timeline-build` (Nikola): generator, timeline, checks, Nikola's five records.
- `case-pages` (Begüm): `case_page.py`, `case.css`, `case.js`, Begüm's five records.
- Only regenerate and commit `docs/` on `main` at integration, to avoid conflicts in generated files.

## Commands

```sh
python3 scripts/draft_preview.py          # preview: drafts too -> preview/ (git-ignored), check, serve on :8000
python3 scripts/build.py                  # release: reviewed records only -> docs/
python3 scripts/check_site.py --expect 10 # links, anchors, count (docs/)
python3 scripts/serve.py                  # serve docs/ at http://localhost:8000/AI-Incident-Database/
```

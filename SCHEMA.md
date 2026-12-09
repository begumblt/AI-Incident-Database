# Record schema and rendering contract

One JSON file per incident: `content/incidents/<slug>.json`. The file name must equal `slug`.

## Record

| Field          | Type                | Notes |
|----------------|---------------------|-------|
| `slug`         | string              | `a-z0-9` and hyphens. URL becomes `cases/<slug>/`. Unique. |
| `title`        | string              | Plain text. |
| `date`         | string              | The author's wording, shown as written (e.g. `"July 2025"`, `"26 April 2025 (moderators' disclosure)"`). |
| `sortDate`     | string              | Internal sort key: `YYYY`, `YYYY-MM` or `YYYY-MM-DD`. Never displayed. |
| `dateNote`     | string, optional    | Separate date context, e.g. a later disclosure date. |
| `summary`      | string              | One line for the timeline card. No line breaks. |
| `researchField`| string              | Shown on the card, e.g. `"Multi-agent oversight"`. |
| `status`       | `"draft"` \| `"in-review"` \| `"accepted"` | Only `accepted` records are published. |
| `sections`     | object              | Exactly the four keys below. |
| `action`       | paragraph           | Plain-language action shown in General, linking to `#governance`. |
| `sources`      | array of source     | |

`sections`:

- `general`: array of paragraph
- `technical`: array of paragraph
- `research`: array of research item. Each item covers method, finding and one limit.
- `governance`: array of paragraph

### Shapes

```json
// paragraph
{ "text": "Plain text, no HTML.", "sourceIds": ["hf-disclosure"] }

// research item
{ "text": "Method … Finding … Limit …", "sourceIds": ["metr-redwood"], "relation": "direct follow-up" }

// source
{ "id": "hf-disclosure", "title": "Hugging Face security disclosure", "url": "https://…" }
```

- `relation` must be `"direct follow-up"` or `"related"`.
- Every `sourceIds` entry must match a `sources[].id` in the same record.
- All text is plain text. The renderer escapes it, so any HTML inside it is shown as literal characters.
- `url` must be `http(s)://`. In drafts only, `"TODO"` is allowed as a placeholder.

## Rendering contract (Nicola, `scripts/case_page.py`)

```python
def render_case(record: dict) -> str:  # complete HTML document
```

- The generator calls it once for each record it publishes and writes the result to `docs/cases/<slug>/index.html`.
- Escape all record text (`html.escape`).
- Use **relative links only**, because the site is served from `/AI-Incident-Database/`:
  home `../../`, assets `../../assets/…`, Impressum `../../impressum/`.
- The page must contain the anchor IDs `general`, `technical`, `research` and `governance`, plus a footer link to the Impressum.
- Put the shared stylesheet and navigation script in `assets/`. The build copies `assets/` to `docs/assets/`.
- Until `case_page.py` exists, `build.py` uses a minimal fallback renderer.

## Commands

```sh
python3 scripts/draft_preview.py            # preview: drafts too -> preview/ (git-ignored), check, serve on :8000
python3 scripts/build.py                  # release: accepted records only -> docs/
python3 scripts/check_site.py --expect 10 # links, anchors, count (docs/)
python3 scripts/serve.py                  # serve docs/ at http://localhost:8000/AI-Incident-Database/
```

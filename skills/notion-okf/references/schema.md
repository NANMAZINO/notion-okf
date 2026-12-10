# Notion OKF Schema and Mapping Reference

This document defines the exact Notion database DDL, its 1:1 mapping to **Open Knowledge Format (OKF v0.3)**, and the JSON contract consumed by `scripts/build_bundle.py`.

---

## 1. Notion Database DDL (`notion-create-database`)

Use this SQL DDL in `notion-create-database`:

```sql
CREATE TABLE (
  "Name" TITLE,
  "Slug" RICH_TEXT COMMENT 'Unique lowercase kebab-case ID used as concepts/<slug>.md',
  "Type" SELECT(
    'concept':blue,
    'decision':purple,
    'runbook':orange,
    'reference':gray,
    'metric':green,
    'glossary':yellow
  ),
  "Status" SELECT(
    'draft':gray,
    'stable':green,
    'deprecated':red
  ),
  "Description" RICH_TEXT COMMENT '1-2 sentence summary for index-only MCP filtering',
  "Tags" MULTI_SELECT(),
  "Resource" URL COMMENT 'Optional URI of the underlying system, repo, or table',
  "Sources" RICH_TEXT COMMENT 'Comma-separated upstream concept slugs or URIs',
  "Stale After" DATE COMMENT 'Optional review deadline (RFC 3339 date)',
  "Last Edited" LAST_EDITED_TIME
)
```

After creation, add the self-relation via `notion-update-data-source` using the database's `collection://...` data source ID:

```sql
ADD COLUMN "Related" RELATION('<data_source_id>')
```

Then create the `Active Index` saved view via `notion-create-view`:

```text
FILTER "Status" != "deprecated"; SHOW "Name", "Slug", "Type", "Status", "Description", "Tags", "Related"; SORT BY "Type" ASC
```

> **Note on `Tags` (`MULTI_SELECT`)**: Notion MCP validates `MULTI_SELECT` values strictly against existing schema options and will reject unregistered tags on `notion-create-pages` / `notion-update-page`. Either add new options first via `notion-update-data-source` (`ALTER COLUMN "Tags" SET MULTI_SELECT(...)`, listing every option to keep), or change `"Tags"` to `RICH_TEXT` (comma-separated) if you prefer freeform tagging without schema updates (`build_bundle.py` supports both).

---

## 2. Notion <-> OKF v0.3 1:1 Mapping

| Notion Element | OKF v0.3 Element | Notes |
|---|---|---|
| Database | Bundle root (`<bundle>/`) | `1 DB = 1 OKF bundle` |
| `Active Index` Saved View | `index.md` | Root `index.md` carries `okf_version: "0.3"`, `title`, `description` |
| Row (Page) | `concepts/<slug>.md` | Concept ID is `concepts/<slug>` |
| `Name` | `title` | Human-readable display title |
| `Type` | `type` *(required)* | Non-empty string; custom types are allowed by OKF |
| `Description` | `description` | Concise 1–2 sentence summary |
| `Status` | `status` | `draft`, `stable`, or `deprecated` |
| `Tags` | `tags` | YAML string list |
| `Resource` | `resource` | Underlying asset URI |
| `Sources` | `sources` | List of upstream concept IDs (`concepts/<slug>`) or URIs |
| `Stale After` | `stale_after` | ISO 8601 / RFC 3339 date |
| `Related` (Relation) | `related` + Markdown links | Mapped to `concepts/<target-slug>` |
| `Last Edited` | `updated_at` | Preserved as ISO 8601 extension field |
| Page URL | `notion_url` | Preserved as provenance extension field |
| Page Body | Markdown body | Notion-flavored Markdown converted cleanly |

---

## 3. `build_bundle.py` Input JSON Contract

`scripts/build_bundle.py build --input <file.json> --output <dir>` expects a JSON object (or bare list of concept objects):

```json
{
  "title": "Engineering Knowledge Bundle",
  "description": "Core architecture, decisions, and operational runbooks.",
  "notion_database_url": "https://www.notion.so/...",
  "concepts": [
    {
      "slug": "auth-token-refresh",
      "title": "Auth Token Refresh Flow",
      "type": "concept",
      "status": "stable",
      "description": "How short-lived access tokens rotate using HTTP-only refresh cookies.",
      "tags": ["auth", "security"],
      "resource": "https://github.com/org/repo/tree/main/src/auth",
      "sources": ["concepts/session-store"],
      "related": ["token-revocation"],
      "stale_after": "2027-06-01",
      "updated_at": "2026-12-10T14:30:00Z",
      "notion_url": "https://www.notion.so/...",
      "body": "# Auth Token Refresh Flow\n\nAccess tokens expire after 15 minutes..."
    }
  ]
}
```

### Normalization Rules
- If `slug` is omitted, `build_bundle.py` derives a kebab-case slug from `title`.
- `related` entries may be bare slugs (`token-revocation`) or concept IDs (`concepts/token-revocation`); both normalize to `concepts/<slug>` and render as relative links (`./token-revocation.md`) in the generated `## Related` section if not already linked in the body.
- `sources` accepts either a list of strings or a comma-separated string.
- Unknown extra fields are omitted from standard keys unless placed under `extra`, preserving clean YAML 1.2 frontmatter.

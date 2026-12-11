# Notion OKF Schema Reference

One Notion database maps to one **OKF v0.3** bundle, one row per `concepts/<slug>.md`. Reuse known collection and view URLs. Otherwise locate the database once by title and fetch its URLs.

## 1. Notion Database DDL

Create the database with `notion-create-database`. Keep the default schema small because Notion includes it in page fetches. Include optional columns below if needed.

```sql
CREATE TABLE (
  "Name" TITLE,
  "Slug" RICH_TEXT COMMENT 'Unique lowercase kebab-case ID (concepts/<slug>.md)',
  "Type" SELECT(
    'concept':blue,
    'decision':purple,
    'runbook':orange,
    'reference':gray,
    'metric':green,
    'glossary':yellow
  ),
  "Status" SELECT('draft':gray, 'stable':green, 'deprecated':red),
  "Description" RICH_TEXT COMMENT '1-2 sentence summary for index-only filtering'
)
```

Add the self-relation with `notion-update-data-source` using the returned collection ID.

```sql
ADD COLUMN "Related" RELATION('<data_source_id>')
```

Create `Active Index` with `notion-create-view` (`type: "table"`, `name: "Active Index"`). Use this `configure` string. If rejected, check `notion://docs/view-dsl-spec`.

```text
FILTER "Status" != "deprecated"; SHOW "Name", "Status", "Description"; SORT BY "Type" ASC
```

Add any of these optional columns in the initial DDL or later with `ADD COLUMN`.

```sql
"Tags" RICH_TEXT,
"Resource" URL,
"Sources" RICH_TEXT COMMENT 'Comma-separated upstream concept slugs or URIs',
"Stale After" DATE,
"Last Edited" LAST_EDITED_TIME
```

Use comma-separated freeform `Tags` or `MULTI_SELECT()` for a controlled vocabulary. Both export formats work. Preserve existing columns and views. Record the bundle title, allowed types and view purpose in the DB description. Return the `data_source_url` and `active_index_view_url` for reuse.

## 2. Write and curate

- Put distinctive topic terms in `Name` so scoped search can distinguish similar pages. Mark drafts and retired versions in the title and remove obsolete labels on promotion. Keep `Status` authoritative. Deprecate with a replacement note instead of deleting.
- Keep one concept per page. Use `Related` links between concepts and a short `Description` with aliases and scope. Keep published slugs stable.
- Read existing properties via `rows` or `notion-fetch` before edits. SQL can lose rich text and link targets. Register new select/multi-select options with `notion-update-data-source` (`ALTER COLUMN ... SET ...`), preserving all existing options because omitted ones are removed.
- For a human stub, fetch its notes. Check the slug across **all** statuses using `rows` with a `Slug` equality filter. Choose related concepts from the active index and use `notion-update-page`. Default to `draft` unless instructed to publish.

## 3. Export a local OKF bundle

1. Use `notion-query-data-sources` in `rows` mode with the [status filter](index.md). Omit the filter for an export including history. **Remove the column projection** to keep all metadata. Paginate with `start_cursor` until complete, then parallel-fetch the page bodies.
2. Write the JSON below. Map blank Notion statuses to `draft`. Keep each row's `notion_url` and map its last edit time to `updated_at`. `related` accepts slugs, `concepts/<slug>`, or Notion page URLs/IDs.
3. Run from the skill directory and report output path, concept counts and validation warnings.

   ```bash
   python scripts/build_bundle.py build --input export.json --output ./my-okf-bundle --title "My Knowledge Bundle"
   python scripts/build_bundle.py validate ./my-okf-bundle
   ```

### `build_bundle.py` input JSON contract

Accepts this object (or a bare list of `concepts`):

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
      "body": "# Auth Token Refresh Flow\n\nAccess tokens expire after 15 minutes...",
      "extra": {}
    }
  ]
}
```

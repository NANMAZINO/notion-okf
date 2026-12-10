# Notion OKF Schema Reference

Exact Notion DDL and `scripts/build_bundle.py` JSON contract for **OKF v0.3**.

## 1. Notion Database DDL

`notion-create-database`:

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
  "Description" RICH_TEXT COMMENT '1-2 sentence summary for index-only filtering',
  "Tags" MULTI_SELECT(),
  "Resource" URL,
  "Sources" RICH_TEXT COMMENT 'Comma-separated upstream concept slugs or URIs',
  "Stale After" DATE,
  "Last Edited" LAST_EDITED_TIME
)
```

`notion-update-data-source` (after creation, using `collection://...` ID):

```sql
ADD COLUMN "Related" RELATION('<data_source_id>')
```

`notion-create-view` (`type: "table"`, `name: "Active Index"`):

```text
FILTER "Status" != "deprecated"; SHOW "Name", "Slug", "Type", "Status", "Description", "Tags", "Related"; SORT BY "Type" ASC
```

> `Tags` may alternatively be `RICH_TEXT` (comma-separated) to allow freeform tags without `ALTER COLUMN` schema updates; `build_bundle.py` accepts both.

## 2. `build_bundle.py` Input JSON Contract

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

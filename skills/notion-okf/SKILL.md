---
name: notion-okf
description: >-
  Manage a Notion database structured as an Open Knowledge Format (OKF)
  bundle for fast, low-token Notion MCP queries and 1:1 local OKF exports.
  Use when bootstrapping, querying, curating, or exporting an OKF Notion DB.
---

# Notion OKF Bundle

1 Notion database = 1 OKF bundle (`concepts/<slug>.md` per row, `Active Index` view = `index.md`). Exact DDL and export JSON contract: [references/schema.md](./references/schema.md).

## 0. Locate Entry Point

Use `data_source_url` (`collection://...`) and `active_index_view_url` (`https://www.notion.so/...?v=...`) from context if given. Otherwise run one targeted `notion-search` for the DB title, then `notion-fetch` the DB to read its `<data-source>` and saved views. Never re-scan the workspace once URLs are known.

## 1. Bootstrap a New Database

1. `notion-create-database` with the DDL in [references/schema.md](./references/schema.md).
2. `notion-update-data-source` using the returned `collection://...` ID to add the `Related` self-relation.
3. `notion-create-view` (`type: "table"`, `name: "Active Index"`, `configure`: view DSL in [references/schema.md](./references/schema.md); fetch `notion://docs/view-dsl-spec` first if rejected).
4. Record the bundle title, allowed `Type` values, and `Active Index` purpose in the DB description; return the `collection://...` and view URLs.

## 2. Query (2-Turn Fast Path)

Avoid workspace `notion-search` and `sql` mode by default (`view`/`rows` have no SQL quotas and preserve rich text and relations).

- **Turn 1 (index only):** `notion-query-data-sources` with `mode: "view"`, `view_url: "<active_index_view_url>"`, `filter_properties: "visible"` (`Active Index` already excludes `deprecated` and returns `stable`/`draft`). Only when `deprecated` history is explicitly requested, use `mode: "rows"` with `filter_properties: ["Name","Slug","Type","Status","Description","Tags","Related"]` and `filter: {"type":"group","operator":"and","filters":[{"type":"property","property":"Status","propertyType":"select","operator":"enum_is","value":{"type":"exact","value":"deprecated"}}]}` (or omit `filter` on <=100-row DBs). Paginate with `start_cursor` only if `has_more` is true and the answer is still missing.
- **Turn 2 (selective fetch):** Parallel `notion-fetch` on only the 1-3 rows directly matching by `Description`, `Type`, `Tags`, or `Related`.
- **Zero-match stop:** If `has_more` is false and no row matches the topic, do not re-query `rows`/`notion-search` or fetch unrelated distractors; answer directly that the topic is undocumented (fetch at most 1 closest page only if its `Description` is genuinely ambiguous).
- **Optional Turn 3:** 1-hop parallel `notion-fetch` on `Related` links if still needed; stop once sufficient evidence is gathered.
- **Lifecycle:** Prefer `stable`, flag `draft` as unverified, ignore `deprecated` unless historical context is requested.

## 3. Write and Curate

- Keep one concept per page; split sprawling docs into `Related`-linked rows.
- Keep `Slug` lowercase kebab-case and do not rename published slugs lightly. Write a 1-2 sentence `Description` sufficient for index-only selection.
- Deprecate (`Status: deprecated` + replacement note) instead of deleting.
- Register new `Type`/`Tags` (`SELECT`/`MULTI_SELECT`) options via `notion-update-data-source` (`ALTER COLUMN ... SET ...`) before writing, preserving all existing options because omitted ones are removed.
- **Human stubs:** Locate via `Active Index` or URL, `notion-fetch` notes, check `Active Index` to avoid duplicate slugs and pick `Related` links, then `notion-update-page` (default `Status: draft` unless told `stable`).
- Always read via `rows` or `notion-fetch` (never `sql`) before editing rich-text properties.

## 4. Export to Local OKF Bundle

1. Fetch all rows with `notion-query-data-sources` (`mode: "rows"`, paginating with `start_cursor` until complete; filter `Status != deprecated` unless requested) and parallel-`notion-fetch` page bodies.
2. Write JSON matching [references/schema.md](./references/schema.md) (`related` accepts slugs, `concepts/<slug>`, or Notion page URLs/IDs).
3. Run:
   ```bash
   python scripts/build_bundle.py build --input export.json --output ./my-okf-bundle --title "My Knowledge Bundle"
   python scripts/build_bundle.py validate ./my-okf-bundle
   ```
4. Report output path, concept counts, and any validation warnings.

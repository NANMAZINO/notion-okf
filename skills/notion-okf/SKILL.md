---
name: notion-okf
description: >-
  Manage a Notion database structured as an Open Knowledge Format (OKF v0.3)
  bundle for fast, low-token Notion MCP queries and clean 1:1 local OKF
  exports. Use when bootstrapping an OKF knowledge database in Notion,
  querying or curating concepts in an OKF Notion database, or exporting a
  Notion database to a local OKF bundle.
---

# Notion OKF Bundle Skill

Operate a single Notion database as an **OKF (Open Knowledge Format v0.3)** bundle:
1 database = 1 bundle, 1 row = 1 concept (`concepts/<slug>.md`), database properties = YAML frontmatter, saved `Active Index` view = `index.md`.

Read [references/schema.md](./references/schema.md) for the exact SQL DDL, property-to-frontmatter mapping, and export JSON schema.

---

## 0. Locate the Bundle Entry Point

Before running any search, check whether the user or context already provides:
- `data_source_url` (`collection://...`)
- `active_index_view_url` (`https://www.notion.so/...?v=...`)

If not known, run a single targeted `notion-search` for the bundle database title, then `notion-fetch` the database to read its `<data-source url="collection://...">` and saved views. Never scan the whole workspace repeatedly once the bundle URLs are known.

---

## 1. Bootstrap a New OKF Database in Notion

Create the database in three steps:

1. **Create the database** with `notion-create-database` using the DDL in [references/schema.md](./references/schema.md) (`Name`, `Slug`, `Type`, `Status`, `Description`, `Tags`, `Resource`, `Sources`, `Stale After`, `Last Edited`).
2. **Add the self-relation** with `notion-update-data-source` using the returned `collection://...` ID to add `"Related" RELATION('<data_source_id>')`.
3. **Create the `Active Index` view** with `notion-create-view` (if Notion rejects the view DSL, fetch `notion://docs/view-dsl-spec` first):
   - `type`: `"table"`
   - `name`: `"Active Index"`
   - `configure`:
     ```text
     FILTER "Status" != "deprecated"; SHOW "Name", "Slug", "Type", "Status", "Description", "Tags", "Related"; SORT BY "Type" ASC
     ```
4. **Record the entry point** in the database description (bundle title, allowed `Type` values, and `Active Index` view purpose) and share the `collection://...` and view URLs with the user.

---

## 2. Read and Query (2-Turn Fast Path)

Avoid `notion-search` across the workspace and avoid `sql` mode by default (`view` and `rows` modes have no SQL plan quotas and preserve rich-text/relations).

- **Turn 1 — Read the index only**:
  - Prefer `notion-query-data-sources` with `mode: "view"`, `view_url: "<active_index_view_url>"`, and `filter_properties: "visible"`. This returns all active rows (`stable`, `draft`, and newly created empty-status pages) while excluding `deprecated`.
  - If `deprecated` history is needed, use `mode: "rows"` with `filter_properties: ["Name", "Slug", "Type", "Status", "Description", "Tags", "Related", "Stale After"]` and an explicit filter.
  - Paginate with `start_cursor` only when `has_more` is true and the answer is not already found.
- **Turn 2 — Selective parallel fetch**:
  - Pick only the 1–3 rows whose `Description`, `Type`, `Tags`, or `Related` match the question.
  - Call `notion-fetch` in parallel for those page URLs.
- **Optional Turn 3 — 1-hop traversal**:
  - If a fetched page's `Related` links point to another required concept, fetch those in parallel. Stop once sufficient evidence is gathered.
- **Lifecycle rules**:
  - Prefer `status: stable`. Flag `draft` concepts as unverified. Ignore `deprecated` concepts unless historical context is requested.

---

## 3. Write and Curate (OKF Invariants)

When creating (`notion-create-pages`) or updating (`notion-update-page`) concept rows, enforce every invariant below:

- **One concept per page**: Keep each page focused on a single entity (concept, decision, runbook, reference, metric, or glossary term). Split sprawling docs into linked concepts.
- **Required fields**:
  - `Name`: Clear human-readable title.
  - `Slug`: Unique lowercase kebab-case identifier (e.g., `auth-token-refresh`). Never rename a published slug lightly; it is the stable export filename and link key.
  - `Type`: Non-empty semantic type (default vocabulary: `concept`, `decision`, `runbook`, `reference`, `metric`, `glossary`).
  - `Status`: `draft`, `stable`, or `deprecated`.
  - `Description`: Concise 1–2 sentence summary enabling index-only selection without opening the page.
- **Cross-linking**: Link related concepts via the `Related` relation property (and optionally page mentions in the body).
- **New `SELECT` / `MULTI_SELECT` options**: Notion MCP rejects unknown `Type` or `Tags` values on `notion-create-pages` and `notion-update-page`. Before writing a new option, register it with `notion-update-data-source` (`ALTER COLUMN ... SET ...`), preserving all existing options because omitted options are removed.
- **Enriching human-created stubs**: When asked to fill in a page a human manually created (often with empty `Status` or `draft`), locate it via `Active Index` or the given URL, `notion-fetch` its notes, check `Active Index` to avoid duplicate slugs and pick `Related` links, then update properties and body via `notion-update-page` (set `Status` to `draft` for review unless the user asks to mark it `stable`).
- **Deprecate instead of deleting**: Set `Status` to `deprecated` and note the replacement concept in `Description` or the body.
- **Safe edits**: Before updating rich-text properties, read the page via `rows` mode or `notion-fetch`, never from `sql` output.

---

## 4. Export to a Local OKF Bundle

When the user asks to export the Notion database into a local OKF bundle (no ongoing sync required):

1. **Fetch all rows** via `notion-query-data-sources` (`mode: "rows"`, paginating with `start_cursor` until complete; filter `Status != deprecated` unless archived/deprecated rows are requested).
2. **Fetch page bodies** in parallel batches via `notion-fetch` for each row URL.
3. **Write a temporary JSON export payload** matching the input contract in [references/schema.md](./references/schema.md), mapping each Notion page ID in `Related` to its target `slug`.
4. **Build and validate the bundle** using the bundled stdlib Python script:
   ```bash
   python scripts/build_bundle.py build --input export.json --output ./my-okf-bundle --title "My Knowledge Bundle"
   python scripts/build_bundle.py validate ./my-okf-bundle
   ```
5. Report the generated directory, concept count, and any validation warnings (missing descriptions, duplicate slugs, or unresolved links).

---
type: concept
title: OKF Bundle Architecture in Notion
description: Maps a single Notion database to an OKF v0.3 bundle for fast MCP retrieval and 1:1 local export.
status: stable
tags:
  - okf
  - notion
  - architecture
related:
  - concepts/notion-mcp-query-pattern
  - concepts/bundle-export-runbook
updated_at: "2026-12-11T00:00:00Z"
---

# OKF Bundle Architecture in Notion

A single Notion database acts as a self-contained **Open Knowledge Format (OKF v0.3)** bundle:

- **Database** = OKF bundle root
- **Row (Page)** = `concepts/<slug>.md`
- **Database properties** = YAML 1.2 frontmatter (`type`, `status`, `description`, `tags`, `related`)
- **`Active Index` saved view** = `index.md`

Keeping `description` to 1-2 sentences and `slug` in stable kebab-case lets agents decide which pages to open without fetching full bodies.

## Related

- [Notion MCP Two-Turn Query Pattern](./notion-mcp-query-pattern.md)
- [Exporting a Notion Database to Local OKF](./bundle-export-runbook.md)

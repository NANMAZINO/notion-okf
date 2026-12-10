---
type: decision
title: Notion MCP Two-Turn Query Pattern
description: Query the Active Index saved view first and selectively fetch only 1-3 matching pages in parallel.
status: stable
tags:
  - notion-mcp
  - performance
  - cost
related:
  - concepts/okf-bundle-architecture
updated_at: "2026-12-11T00:00:00Z"
---

# Notion MCP Two-Turn Query Pattern

## Decision

Always read from the bundle database in two turns instead of running workspace-wide `notion-search`:

1. Call `notion-query-data-sources` with `mode: "view"`, `view_url` set to `Active Index`, and `filter_properties: "visible"`.
2. Pick the 1-3 matching rows using `Description`, `Type`, and `Related`, then call `notion-fetch` in parallel.

## Rationale

- Eliminates noisy workspace searches and blind page fetches.
- Avoids SQL plan quota limits by relying on `view` and `rows` modes.
- Keeps prompt token overhead minimal while preserving full rich-text fidelity.

## Related

- [OKF Bundle Architecture in Notion](./okf-bundle-architecture.md)

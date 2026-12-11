---
type: decision
title: Notion MCP Query Pattern
description: Search once for a single topic or reuse an index for a series of questions. Check page status before citing policy.
status: stable
tags:
  - notion-mcp
  - performance
  - cost
related:
  - concepts/okf-bundle-architecture
updated_at: "2026-12-11T00:00:00Z"
---

# Notion MCP Query Pattern

## Decision

1. For one topic, use the collection's `data_source_url` with `notion-search` and a distinctive term such as `webhook retry`. For a series, keep the Active Index rows and URLs in the current session. Match terms against both `Name` and `Description`. Skip discovery for known URLs.
2. Fetch only the missing sources in parallel. Check each page's `Status` before citing it. Use stable pages for current policies. Search separately for history because the Active Index excludes retired versions.

## Rationale

A targeted search avoids reading every row for one fact. Across a series, one index can save repeated searches. A summary can reveal a relevant page even when its title omits the keyword. A missed index entry calls for a scoped search. Report the limits of a failed search.

## Related

- [OKF Bundle Architecture in Notion](./okf-bundle-architecture.md)

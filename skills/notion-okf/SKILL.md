---
name: notion-okf
description: Query, create, curate, or export a Notion database organized as an Open Knowledge Format (OKF) bundle.
---

# Notion OKF

For creating, curating, or exporting a bundle, read [references/schema.md](references/schema.md).

## Read

Reuse verified facts and URLs within the same conversation, account, and collection; refresh after edits or when freshness is requested. If URLs are unknown, locate the database once by title and fetch its `collection://` URL.

- **Single-topic question or history lookup:** Use `notion-search` scoped to `data_source_url` (`page_size: 5`, `max_highlight_length: 90`). Match the KB's document language (for non-English questions against English/bilingual KBs, include English keywords or use the second alias search in the other language). Skip titles marked `Legacy` or `Draft` for current policy; include them when historical `deprecated` policy is explicitly requested (do not fetch the replacement page if the historical page already states the replacement date and policy).
- **Zero-match stop:** If scoped search returns no page directly addressing the topic, try at most 1 alias search (2 searches total). Never fetch tangential pages to confirm absence; state what was checked and that the topic is undocumented.
- **Multi-part / cross-concept question (2+ distinct sub-topics) or multi-question series:** Query `Active Index` once via `notion-query-data-sources` with `{"data":{"mode":"view","view_url":"<active_index_view_url>","filter_properties":["Name","Status","Description"],"page_size":100}}`, match both `Name` and `Description`, and reuse the rows across follow-ups. For `rows` filters, pagination, or fallback rules, read [references/index.md](references/index.md).

Fetch known or matched URLs directly with parallel `notion-fetch` (typically 1-3 pages). Always verify page `Status`: use `stable` for current policy, flag `draft` or blank as unverified, and reserve `deprecated` for requested history. Follow `Related` links only when evidence is still missing. Copy page URLs from results and never turn a `view://` ID into a page link.

---
type: runbook
title: Exporting a Notion Database to Local OKF
description: Step-by-step procedure to extract rows and page bodies via Notion MCP and build a validated local OKF bundle.
status: stable
tags:
  - export
  - okf
  - runbook
related:
  - concepts/okf-bundle-architecture
updated_at: "2026-12-11T00:00:00Z"
---

# Exporting a Notion Database to Local OKF

## Steps

1. Query all active rows from the Notion OKF database using `notion-query-data-sources` (`mode: "rows"`, paginating with `start_cursor`).
2. Fetch page bodies in parallel batches using `notion-fetch`.
3. Write the combined JSON payload matching the `build_bundle.py` input contract.
4. Run the builder and validator:

```bash
python skills/notion-okf/scripts/build_bundle.py build --input export.json --output ./my-bundle --title "My Bundle"
python skills/notion-okf/scripts/build_bundle.py validate --strict ./my-bundle
```

## Related

- [OKF Bundle Architecture in Notion](./okf-bundle-architecture.md)

# Filtered Index Lookup

Use `notion-query-data-sources` for multi-question series, exhaustive coverage checks, or disambiguation when scoped `notion-search` is ambiguous or unavailable. Pass query parameters inside the top-level `data` object.

- **Active topics (including unverified stubs):** Query the saved `Active Index` view (`active_index_view_url`). Project only the columns needed (`Description` when titles alone are insufficient or checking coverage):

  ```json
  {"data":{"mode":"view","view_url":"<active_index_view_url>","filter_properties":["Name","Status","Description"],"page_size":100}}
  ```

- **Without a saved view (or for explicit `deprecated` history):** Use `mode: "rows"` on `data_source_url`. Change `enum_is_not` to `enum_is` for retired versions, or add a `Slug` condition (`propertyType: "text"`, `operator: "string_is"`) to look up a known slug across all statuses:

  ```json
  {"data":{"mode":"rows","data_source_url":"<data_source_url>","filter_properties":["Name","Status","Description"],"filter":{"type":"group","operator":"and","filters":[{"type":"property","property":"Status","propertyType":"select","operator":"enum_is_not","value":{"type":"exact","value":"deprecated"}}]}}}
  ```

- **Pagination & absence:** Continue with `start_cursor: next_cursor` only while needed. A partial or failed lookup cannot establish absence; do not expand to workspace-wide search.
- **Citations:** Copy page URLs directly from tool results. For an index-only check, cite the database URL and name the view; never turn a `view://` ID into a page link.
- **Plan limits:** If `rows` or `sql` hits a workspace limit, use the saved `Active Index` view for active rows and scoped `notion-search` with page `Status` checks for history. Never substitute `Active Index` for an all-status export.

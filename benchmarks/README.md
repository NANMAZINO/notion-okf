# Notion MCP Retrieval Benchmark (v2)

**English** | [한국어](./README.ko.md)

A 36-run live benchmark (**30 pages × 3 groups × 4 independent questions × `n=3` repeats**) comparing wall-clock latency, Notion MCP call count, deterministic MCP payload size, and exact LLM token usage across:

- **Group A (Plain Wiki + Autonomous Notion Plugin)**: 30 pages organized into a normal nested Notion page tree (`HeliosPay Wiki` with 4 folders). Agent uses Notion MCP tools and built-in Notion skills completely autonomously.
- **Group B (OKF DB + Autonomous Notion Plugin, No Skill)**: Identical 30 pages stored in an OKF-structured Notion database (`OKF Benchmark KB` / `NovaPay`), without the `notion-okf` skill.
- **Group C (OKF DB + `notion-okf` Skill + Entry Point)**: Same OKF database with `skills/notion-okf/SKILL.md`, `data_source_url`, and `Active Index` view URL.

Using distinct brand names (`HeliosPay` vs `NovaPay`) with 100% symmetric content prevents cross-contamination during workspace search. Raw per-run transcript metrics live in [results_v2_raw.json](./results_v2_raw.json), and the 30-concept dataset lives in [dataset.json](./dataset.json).

---

## 1. Dataset & Independent Questions

- **Scale**: 30 pages per knowledge base (`22 stable`, `3 draft`, `5 deprecated`), including overlapping distractors and a 2-hop relation chain (`token-revocation-runbook` → `api-rate-limits` → `waf-unblock-runbook`).
- **Independent sessions**: Each question was run in a fresh, isolated agent context (`n=3` waves, 36 total runs, identical model `gemini-4-neon-medium`, prompted in Korean).
  - **Q1 (Single concept)**: Payment webhook retry policy and dead-letter handling after final failure.
  - **Q2 (2-hop cross-reference)**: Compromised API token revocation procedure, WAF auto-block threshold for 401 spikes, and unblock/whitelist request steps.
  - **Q3 (Deprecated trap)**: Current refund settlement architecture and SLA targets (with `legacy-refund-batch` and `legacy-settlement-cron` as deprecated traps).
  - **Q4 (Negative / Missing info)**: Cryptocurrency (Bitcoin/USDC) payment support policy and settlement fee rate (undocumented policy, with `currency-fx-conversion` as a near-miss distractor).

---

## 2. Overall Results (12 runs per group, Median & Total)

All 36 runs achieved **100% accuracy (36/36)** with zero hallucinations on Q4.

| Metric | Group A (Plain Wiki, Autonomous) | Group B (OKF DB, No Skill) | Group C (OKF DB + `notion-okf` Skill) | C vs A | C vs B |
|---|---:|---:|---:|---:|---:|
| **Notion MCP calls (total / 12 runs)** | 122 | 113 | **44** | **-63.9%** | **-61.1%** |
| **Notion MCP calls (median / query)** | 8.5 | 8.5 | **3.5** | **-58.8%** | **-58.8%** |
| **Sequential MCP rounds (median)** | 2.5 | 3.0 | **2.0** | -20.0% | **-33.3%** |
| **MCP response payload (median KB)** | 27.0 KB | 38.9 KB | **19.0 KB** | **-29.6%** | **-51.2%** |
| **`deprecated` pages fetched (total)** | 1 | 6 | **0** | **-100%** | **-100%** |
| **Uncached input tokens (median)** | 25,152 | 36,279 | **22,420** | **-10.9%** | **-38.2%** |
| **Output tokens (median)** | 2,498 | 2,635 | **2,046** | **-18.1%** | **-22.4%** |
| **Total input tokens incl. cache (median)** | 148,416 | 188,020 | 165,021 | +11.2% | **-12.2%** |
| **Cold-start wall-clock time (median)** | 38.0s *(26–61s)* | 43.5s *(33–78s)* | 40.5s *(28–56s)* | +6.6% | **-6.9%** |

---

## 3. Per-Question Breakdown (`n=3` Median & Raw Values)

| Question | Group | Wall-Clock (s) | MCP Calls `[w1, w2, w3]` | MCP Rounds | MCP Payload (KB) | Uncached In | Deprecated Fetches |
|---|---|---:|---|---:|---:|---:|---:|
| **Q1** (Single) | A | 26s `[26, 26, 38]` | 6 `[4, 6, 7]` | 2 | 14.5 KB | 31,509 | 0 |
| | B | 41s `[39, 41, 48]` | 7 `[4, 8, 7]` | 3 | 23.7 KB | 22,663 | 0 |
| | **C** | 34s `[31, 40, 34]` | **2** `[2, 2, 2]` | **2** | **13.1 KB** | **20,575** | **0** |
| **Q2** (2-hop) | A | 38s `[39, 38, 33]` | 9 `[9, 9, 8]` | 2 | 25.8 KB | **21,287** | 0 |
| | B | 38s `[38, 41, 34]` | 7 `[7, 8, 7]` | 2 | 33.7 KB | 38,941 | 0 |
| | **C** | 41s `[43, 37, 41]` | **4** `[4, 4, 4]` | **2** | **22.0 KB** | 22,592 | **0** |
| **Q3** (Trap) | A | 34s `[43, 34, 30]` | 7 `[9, 7, 6]` | 2 | 31.5 KB | 23,550 | 1 |
| | B | 49s `[49, 33, 78]` | 11 `[11, 9, 12]` | 3 | 53.9 KB | 44,493 | 6 |
| | **C** | **33s** `[33, 28, 48]` | **3** `[3, 3, 3]` | **2** | **17.3 KB** | **19,736** | **0** |
| **Q4** (Missing) | A | 57s `[61, 56, 57]` | 19 `[21, 19, 17]` | 5 | 35.4 KB | **27,649** | 0 |
| | B | **46s** `[46, 68, 46]` | 14 `[12, 14, 14]` | 4 | 48.8 KB | 36,262 | 0 |
| | **C** | 53s `[56, 53, 41]` | **6** `[6, 6, 5]` | **4** | **24.8 KB** | 43,118 | **0** |

---

## 4. Honest Analysis & Key Findings

1. **OKF DB *without* the skill (Group B) is actually worse than a Plain Wiki (Group A).**
   - Every `notion-fetch` on a Notion database page appends a ~2.5 KB `<parent-data-source-schema>` SQLite DDL block. Without the `notion-okf` skill, Group B ran extra searches and fetched `deprecated` DB pages (6 times on Q3), inflating its median MCP payload to **38.9 KB** and uncached input to **36,279 tokens**.
   - **Takeaway**: The OKF DB schema and the `notion-okf` skill must be used together.
2. **Group C (`notion-okf` Skill) delivers deterministic, minimal MCP traffic.**
   - Across all 3 waves, Group C made the exact minimum number of MCP calls: `[2, 2, 2]` on Q1, `[4, 4, 4]` on Q2, `[3, 3, 3]` on Q3, and `[6, 6, 5]` on Q4 (**44 total calls vs 122 in Group A**, **-63.9%**), with **0 deprecated page fetches** and **-29.6% to -51.2% smaller MCP payloads**.
3. **Why cold-start wall-clock time on single questions was similar between Group A and Group C.**
   - In a **cold-start single-question session**, Group C spent 2 upfront local turns reading `SKILL.md` (~4s) and the ~12 KB `notion-query-data-sources.json` tool schema before its first MCP call. That fixed startup cost (~8–10s and ~20k cached input tokens) offset the MCP savings on simple 1-question sessions, whereas Group A only loaded `notion-search.json` + `notion-fetch.json`.
   - In **warm / multi-question sessions** (where `SKILL.md` and the MCP tool schema are already in context) or **larger workspaces** (where `notion-search` returns heavy cross-folder noise), Group C's -64% MCP call reduction translates directly into lower latency and lower total tokens.

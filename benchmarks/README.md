# Notion MCP Retrieval Benchmark (2026-12-11)

**English** | [한국어](./README.ko.md)

A live benchmark (**45 pages × 3 groups × 8 independent questions**, 24 runs) comparing Notion MCP call count, sequential rounds, MCP payload size, token usage, and wall-clock latency across:

- **Group A (Plain Wiki + Autonomous Notion Plugin)**: 45 pages in a normal nested page tree (`HeliosPay Wiki` with 4 folders). The agent picks Notion MCP tools on its own.
- **Group B (OKF DB + Autonomous Notion Plugin, No Skill)**: The same 45 pages in an OKF-structured Notion database (`OKF Benchmark KB` / `NovaPay`), without the `notion-okf` skill.
- **Group C (OKF DB + `notion-okf` Skill + Entry Point)**: The same database with [SKILL.md](../skills/notion-okf/SKILL.md), `data_source_url`, and the `Active Index` view URL.

Both knowledge bases hold identical content under different brand names (`HeliosPay` vs `NovaPay`) so workspace search cannot cross-contaminate; Group A prompts swap the brand name accordingly. Files:

- [dataset.json](./dataset.json): the 45 concepts
- [questions.json](./questions.json): prompts, deterministic answer assertions, and call budgets
- [results.json](./results.json): per-run metrics, tool sequences, and full answers
- [score.py](./score.py): stdlib scorer (`python benchmarks/score.py`, exits non-zero if any Group C run fails)

---

## 1. Dataset & Questions

- **Scale**: 45 pages (`33 stable`, `4 draft`, `7 deprecated`, 1 empty-status stub), mixed Korean/English, with tables, CLI runbooks, conflicting draft/stable policies, near-miss distractors, and a 2-hop relation chain (`token-revocation-runbook` → `api-rate-limits` → `waf-unblock-runbook`).
- **Independent sessions**: Each run used a fresh, isolated agent context (`n=1` per cell, model `gemini-4-neon-medium`, prompted in Korean).

| ID | Scenario | What it tests |
|---|---|---|
| Q1 | Single lookup | Webhook retry schedule and dead-letter replay |
| Q2 | 2-hop relation | Token revocation → WAF 401 threshold → unblock procedure |
| Q3 | Deprecated trap | Current refund architecture & SLA (legacy batch docs must not leak) |
| Q4 | True negative | Crypto payment policy (undocumented; must say so) |
| Q5 | Stable vs draft | Current merchant fees (2027 draft must not be quoted as current) |
| Q6 | Historical query | 2024 fee schedule (deprecated read is intended) |
| Q7 | Korean cross-concept | Virtual-account mismatch error + KFTC night maintenance queue |
| Q8 | Near-miss stress | 3DS2 exemption thresholds (must not answer "undocumented") |

---

## 2. Overall Results (8 runs per group, Median & Total)

| Metric | Group A (Plain Wiki) | Group B (OKF DB, No Skill) | Group C (OKF DB + Skill) | C vs A | C vs B |
|---|---:|---:|---:|---:|---:|
| **Accurate answers** | 8/8 | 7/8 | **8/8** | | |
| **Notion MCP calls (total)** | 60 | 55 | **21** | **-65.0%** | **-61.8%** |
| **Notion MCP calls (median / query)** | 6.5 | 6.0 | **2.5** | **-61.5%** | **-58.3%** |
| **Sequential MCP rounds (median)** | 2.5 | 2.5 | **2.0** | -20.0% | -20.0% |
| **Unintended `deprecated` fetches** | 0 | 3 | **0** | | **-100%** |
| **MCP response payload (median)** | 17.4 KB | 27.0 KB | **7.3 KB** | **-58.0%** | **-73.0%** |
| **Uncached input tokens (median)** | **17,462** | 30,733 | 18,808 | +7.7% | **-38.8%** |
| **Output tokens (median)** | 2,238 | 2,044 | **2,031** | -9.2% | -0.6% |
| **Total input incl. cache (median)** | **125,564** | 148,532 | 148,452 | +18.2% | -0.1% |
| **Cold-start wall-clock (median)** | 33.5s *(20–46s)* | **28.5s** *(21–51s)* | 35.5s *(30–46s)* | +6.0% | +24.6% |

`deprecated` fetches on Q6 are excluded from the unintended count because the question asks for history. Group B's inaccurate answer is Q3, which quoted legacy SLA values (`72시간`, `02:00 KST`) after fetching two deprecated pages.

---

## 3. Per-Question Breakdown

| Question | Group | Wall-Clock | MCP Calls | Rounds | Payload | Uncached In | Deprecated Fetches |
|---|---|---:|---:|---:|---:|---:|---:|
| **Q1** Single | A | 20s | 4 | 2 | 13.2 KB | 30,056 | 0 |
| | B | 22s | 4 | 2 | 17.7 KB | 29,490 | 0 |
| | **C** | 40s | **2** | 2 | **6.7 KB** | **18,541** | 0 |
| **Q2** 2-hop | A | 33s | 8 | 2 | 19.1 KB | 16,462 | 0 |
| | B | 30s | 7 | 2 | 30.9 KB | 37,769 | 0 |
| | **C** | 43s | **4** | 2 | 22.3 KB | 25,076 | 0 |
| **Q3** Trap | A | 38s | 9 | 3 | 21.8 KB | 33,872 | 0 |
| | B | 45s | 10 | 3 | 61.9 KB | 31,410 | 2 |
| | **C** | **36s** | **3** | **2** | **10.8 KB** | **19,102** | 0 |
| **Q4** Negative | A | 46s | 18 | 4 | 28.7 KB | 38,721 | 0 |
| | B | 51s | 11 | 6 | 55.2 KB | 27,622 | 0 |
| | **C** | **31s** | **2** | **2** | **0.5 KB** | **15,874** | 0 |
| **Q5** Draft conflict | A | 34s | 7 | 3 | 21.1 KB | 16,061 | 0 |
| | B | 37s | 9 | 3 | 38.8 KB | 41,903 | 1 |
| | **C** | **30s** | **2** | **2** | **7.3 KB** | **15,400** | 0 |
| **Q6** Historical | A | 43s | 6 | 3 | 15.6 KB | 18,461 | 1 |
| | B | 27s | 5 | 3 | 23.1 KB | 37,043 | 1 |
| | **C** | 46s | **3** | 3 | **6.8 KB** | 19,113 | 1 |
| **Q7** Korean | A | 27s | 4 | 2 | 11.9 KB | 12,794 | 0 |
| | B | 21s | 5 | 2 | 20.4 KB | 14,613 | 0 |
| | **C** | 35s | **3** | 2 | 18.9 KB | 15,742 | 0 |
| **Q8** Near-miss | A | 31s | 4 | 2 | 11.7 KB | 16,100 | 0 |
| | B | 23s | 4 | 2 | 18.7 KB | 30,056 | 0 |
| | **C** | 35s | **2** | 2 | **7.4 KB** | 19,074 | 0 |

---

## 4. Analysis

1. **Hybrid routing cuts both MCP calls and payload sharply.** Single-topic queries (Q1, Q3, Q4, Q5, Q6, Q8) use `notion-search` scoped to `data_source_url` (`page_size: 5`, `max_highlight_length: 90`), avoiding the 12 KB query-tool schema and full index dump. Multi-part queries (Q2, Q7) use one 3-column `Active Index` view query (`Name`, `Status`, `Description`) plus parallel fetches. Group C cuts median MCP payload to **7.3 KB (-58.0% vs A, -73.0% vs B)** and total calls to **21 (-65.0% vs A)**.
2. **An OKF DB without the skill is the worst of both worlds.** Group B kept using workspace search, fetched deprecated pages on Q3 and Q5, and was the only group to leak legacy values into an answer. Every DB page fetch also appends a ~2.5 KB `<parent-data-source-schema>` block, which is why B's median payload is the largest (27.0 KB).
3. **Zero-match stop and bilingual keyword hygiene prevent wasted fetches.** On Q4 (undocumented crypto policy), Group C stopped after 2 scoped searches (**0.5 KB payload, 15,874 uncached tokens**) vs 18 calls (28.7 KB) in Group A and 11 calls (55.2 KB) in Group B.
4. **Cold-start overhead is small and amortizes in multi-turn sessions.** In a fresh 1-question session, Group C reads the 18-line `SKILL.md` first, adding one local turn (~4–6s). In multi-question sessions, reusing the 3-column `Active Index` rows eliminates repeated discovery calls altogether.

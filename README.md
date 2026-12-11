# notion-okf

**English** | [한국어](./README.ko.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![OKF](https://img.shields.io/badge/Format-OKF-emerald.svg)](./skills/notion-okf/references/schema.md)
[![Python](https://img.shields.io/badge/Python-3.10%2B%20(stdlib%20only)-3776AB.svg)](./skills/notion-okf/scripts/build_bundle.py)
[![Benchmark](https://img.shields.io/badge/Notion%20MCP%20Calls--65%25-orange.svg)](./benchmarks/README.md)

**Make Notion MCP faster, cheaper, and cleaner — without local folder syncing or extra API tokens.**

`notion-okf` is an agent skill and lightweight toolkit for structuring a single Notion database as an **Open Knowledge Format (OKF)** bundle. Your AI agent queries Notion in **2 predictable turns**, avoids reading stale `deprecated` pages, and can export the entire database 1:1 into a portable local OKF Markdown bundle whenever you need it.

---

## How It Works

```mermaid
flowchart LR
    subgraph Default["Default Notion MCP"]
        A1[Question] --> A2["Workspace search (x3-4)"]
        A2 --> A3["Fetch noisy & deprecated pages"]
        A3 --> A4["Follow-up searches / retries"]
    end

    subgraph OKF["With notion-okf (2-Turn Fast Path)"]
        B1[Question] --> B2["Turn 1: Scoped DB search (1 topic) or 3-col Active Index (multi-part / series)"]
        B2 --> B3["Turn 2: Parallel fetch 1-3 exact pages"]
        B3 --> B4["Answer (0 unintended deprecated reads)"]
    end
```

### The Core Idea (1 Database = 1 OKF Bundle)

You only need **5 core columns** plus one saved view (`Active Index`, filtered by `Status != deprecated`):

| Column | Role | Why It Matters |
|---|---|---|
| `Name` | Human-readable title | Standard Notion page title |
| `Slug` | Stable kebab-case ID (`auth-token-policy`) | Keeps exported filenames & links unbroken even when titles change |
| `Type` | Semantic type (`concept`, `decision`, `runbook`, ...) | Required by OKF; customizable to any domain |
| `Status` | `draft` / `stable` / `deprecated` | Filters out retired docs without deleting history |
| `Description` | Concise 1–2 sentence summary | Lets the agent pick the right pages **before** fetching bodies |

Everything else (`Related`, `Tags`, `Resource`, `Sources`, `Stale After`, or your own custom properties) is optional.

---

## Benchmark Highlights (2026-12-11)

Measured live on a 45-page knowledge base across 3 groups × 8 independent questions (single lookup, 2-hop relation, deprecated trap, undocumented policy, stable vs draft conflict, deprecated history, Korean cross-concept, near-miss):

| Condition | Accurate | Total MCP Calls | Median Calls / Query | Median Payload | Unintended Deprecated Fetches |
|---|---:|---:|---:|---:|---:|
| Group A (Plain Wiki + Autonomous Notion Plugin) | 8/8 | 60 | 6.5 | 17.4 KB | 0 |
| Group B (OKF DB + Autonomous, No Skill) | 7/8 | 55 | 6.0 | 27.0 KB | 3 |
| **Group C (OKF DB + `notion-okf` Skill)** | **8/8** | **21 (-65%)** | **2.5** | **7.3 KB (-58%)** | **0** |

> **Key takeaways**
> - **Structure + Skill must pair**: Using an OKF DB *without* the skill (Group B) kept relying on workspace search, read `deprecated` rows, and was the only group to leak legacy values into an answer.
> - **Cuts both calls and payload**: Scoped DB search handles single-topic queries without loading the full index, while multi-part queries and series reuse a slim 3-column `Active Index` (`Name`, `Status`, `Description`). Median MCP payload drops to **7.3 KB (-58% vs plain wiki, -73% vs unassisted DB)**.
> - **Biggest wins on hard questions & warm sessions**: An undocumented-policy question took 2 scoped searches (**0.5 KB payload**) vs 18 calls (28.7 KB) on a plain wiki. In a continuous 8-question warm session, Group C cut total calls to **15 (-44% vs A)**, median rounds to **1.0**, and achieved the fastest median latency (**19.0s** vs 20.0s A, 21.5s B).

Full methodology, per-question breakdown, and raw logs: [benchmarks/README.md](./benchmarks/README.md)

---

## Installation

### Prerequisites
- Any AI coding/chat agent connected to the **Notion MCP server** (`https://mcp.notion.com/mcp`)
- *(Optional, for local OKF export only)* Python 3.10+ (standard library only, zero pip dependencies)

### Install the Skill

Download `notion-okf-skill.zip` from the [latest GitHub Release](https://github.com/NANMAZINO/notion-okf/releases/latest) and extract `notion-okf/` into your agent's skills directory:

| Agent / Tool | Project-level Path | Global Path |
|---|---|---|
| **Claude Code** | `.claude/skills/notion-okf/` | `~/.claude/skills/notion-okf/` |
| **Codex CLI** | `.agents/skills/notion-okf/` | `~/.codex/skills/notion-okf/` |
| **Cursor** | `.cursor/skills/notion-okf/` | `~/.cursor/skills/notion-okf/` |
| **Antigravity** | `.agents/skills/notion-okf/` | `~/.gemini/config/skills/notion-okf/` |
| **Other MCP Agents** | Include [SKILL.md](./skills/notion-okf/SKILL.md) in `AGENTS.md`, `CLAUDE.md`, or system instructions | — |

```bash
# Quick install via Release zip (no git clone required)
mkdir -p .agents/skills
curl -fsSL https://github.com/NANMAZINO/notion-okf/releases/latest/download/notion-okf-skill.zip -o notion-okf-skill.zip
unzip -o notion-okf-skill.zip -d .agents/skills && rm notion-okf-skill.zip
```

---

## Quickstart Prompts

Once installed, talk to your agent naturally:

| Goal | Example Prompt |
|---|---|
| **Bootstrap a DB** | *"Use the `notion-okf` skill to create a new OKF knowledge database under my Engineering page."* |
| **Query fast** | *"Check our OKF Notion database for the webhook retry policy."* |
| **Capture / Enrich** | *"Add this architecture decision to the OKF Notion DB"* or *"Fill in the draft page I just created."* |
| **Export locally** | *"Export our OKF Notion database to `./docs/knowledge-bundle` and validate it."* |

---

## Local OKF Export CLI (`build_bundle.py`)

When you want an offline, Git-versioned OKF snapshot (`index.md` + `concepts/<slug>.md` with YAML 1.2 frontmatter and rewritten relative links):

```bash
# Build an OKF bundle from an exported JSON payload
python skills/notion-okf/scripts/build_bundle.py build \
  --input export.json \
  --output ./my-bundle \
  --title "My Knowledge Bundle"

# Validate OKF conformance (use --strict to fail on warnings too)
python skills/notion-okf/scripts/build_bundle.py validate --strict ./my-bundle
```

See [examples/sample-bundle/index.md](./examples/sample-bundle/index.md) for a sample exported bundle.

---

## Repository Layout

```text
notion-okf/
├── README.md                         # English README
├── README.ko.md                      # Korean README
├── skills/
│   └── notion-okf/
│       ├── SKILL.md                  # Lightweight read-first agent skill (18 lines)
│       ├── references/
│       │   ├── index.md              # Filtered view/rows lookup & fallback rules
│       │   └── schema.md             # Notion DDL, write/curate workflows, export contract
│       └── scripts/
│           └── build_bundle.py       # Stdlib-only OKF builder & validator
├── benchmarks/
│   ├── README.md                     # Benchmark report (English)
│   ├── README.ko.md                  # Benchmark report (Korean)
│   ├── dataset.json                  # 45-concept NovaPay test dataset
│   ├── questions.json                # Questions, answer assertions & call budgets
│   ├── results.json                  # Cold-start per-run metrics, tool sequences & answers
│   ├── results_warm.json             # Warm-start (continuous session) metrics & answers
│   └── score.py                      # Deterministic benchmark scorer
├── examples/
│   └── sample-bundle/                # Example exported OKF bundle
└── tests/
    └── test_build_bundle.py          # Unit tests for build_bundle.py
```

## Run Tests

```bash
python -m unittest discover -s tests -v
```

## License

[MIT](./LICENSE)

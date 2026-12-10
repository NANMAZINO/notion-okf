# notion-okf

**English** | [한국어](./README.ko.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![OKF](https://img.shields.io/badge/OKF-v0.3-emerald.svg)](./skills/notion-okf/references/schema.md)
[![Python](https://img.shields.io/badge/Python-3.10%2B%20(stdlib%20only)-3776AB.svg)](./skills/notion-okf/scripts/build_bundle.py)
[![Benchmark](https://img.shields.io/badge/Notion%20MCP%20Calls--64%25-orange.svg)](./benchmarks/README.md)

**Make Notion MCP faster, cheaper, and cleaner — without local folder syncing or extra API tokens.**

`notion-okf` is an agent skill and lightweight toolkit for structuring a single Notion database as an **Open Knowledge Format (OKF v0.3)** bundle. Your AI agent queries Notion in **2 predictable turns**, avoids reading stale `deprecated` pages, and can export the entire database 1:1 into a portable local OKF Markdown bundle whenever you need it.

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
        B1[Question] --> B2["Turn 1: Read Active Index view (1 call)"]
        B2 --> B3["Turn 2: Parallel fetch 1-3 exact pages"]
        B3 --> B4["Answer (0 deprecated reads)"]
    end
```

### The Core Idea (1 Database = 1 OKF Bundle)

You only need **5 core columns** plus one saved view (`Active Index`, filtered by `Status != deprecated`):

| Column | Role | Why It Matters |
|---|---|---|
| `Name` | Human-readable title | Standard Notion page title |
| `Slug` | Stable kebab-case ID (`auth-token-policy`) | Keeps exported filenames & links unbroken even when titles change |
| `Type` | Semantic type (`concept`, `decision`, `runbook`, ...) | Required by OKF v0.3; customizable to any domain |
| `Status` | `draft` / `stable` / `deprecated` | Filters out retired docs without deleting history |
| `Description` | Concise 1–2 sentence summary | Lets the agent pick the right pages **before** fetching bodies |

Everything else (`Related`, `Tags`, `Resource`, `Sources`, `Stale After`, or your own custom properties) is optional.

---

## Benchmark Highlights (36 Live Runs)

Measured on a 30-page knowledge base across 3 groups × 4 independent questions (single lookup, 2-hop relation, deprecated trap, undocumented policy) × `n=3` repeats (**100% accuracy across all 36 runs**):

| Condition | Total MCP Calls (12 runs) | Median Calls / Query | Median MCP Payload | Deprecated Fetches | Median Uncached Input |
|---|---:|---:|---:|---:|---:|
| Group A (Plain Wiki + Autonomous Notion Plugin) | 122 | 8.5 | 27.0 KB | 1 | 25,152 |
| Group B (OKF DB + Autonomous, No Skill) | 113 | 8.5 | 38.9 KB | 6 | 36,279 |
| **Group C (OKF DB + `notion-okf` Skill)** | **44 (-64%)** | **3.5** | **19.0 KB (-30% / -51%)** | **0** | **22,420** |

> **Key takeaways**
> - **Structure + Skill must pair**: Using an OKF DB *without* the skill (Group B) performed worse than a plain wiki because repeated DB page fetches include parent schema overhead and hit `deprecated` rows.
> - **Scales with warm sessions & workspace size**: Single-question cold starts pay a one-time ~8–10s overhead to load `SKILL.md` and tool schemas; from the second query onward in a session (or on 100+ page workspaces), the **-64% MCP call reduction** translates directly into faster responses and lower token costs.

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

When you want an offline, Git-versioned OKF v0.3 snapshot (`index.md` + `concepts/<slug>.md` with YAML 1.2 frontmatter and rewritten relative links):

```bash
# Build an OKF v0.3 bundle from an exported JSON payload
python skills/notion-okf/scripts/build_bundle.py build \
  --input export.json \
  --output ./my-bundle \
  --title "My Knowledge Bundle"

# Validate OKF v0.3 conformance (use --strict to fail on warnings too)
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
│       ├── SKILL.md                  # Agent skill (Bootstrap, Query, Curate, Export)
│       ├── references/
│       │   └── schema.md             # Notion DDL, OKF mapping, export JSON schema
│       └── scripts/
│           └── build_bundle.py       # Stdlib-only OKF v0.3 builder & validator
├── benchmarks/
│   ├── README.md                     # 36-run v2 benchmark report (English)
│   ├── README.ko.md                  # 36-run v2 benchmark report (Korean)
│   ├── dataset.json                  # 30-concept NovaPay test dataset
│   └── results_v2_raw.json           # Per-run latency, call counts, payload & token metrics
├── examples/
│   └── sample-bundle/                # Example exported OKF v0.3 bundle
└── tests/
    └── test_build_bundle.py          # Unit tests for build_bundle.py
```

## Run Tests

```bash
python -m unittest discover -s tests -v
```

## License

[MIT](./LICENSE)

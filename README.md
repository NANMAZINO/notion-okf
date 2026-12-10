# notion-okf

**English** | [한국어](./README.ko.md)

Structure a single Notion database as an **Open Knowledge Format (OKF v0.3)** bundle so AI agents can query Notion via **Notion MCP** faster and with fewer tokens, while remaining 1:1 exportable to a local OKF bundle on demand.

No background sync daemon or separate Notion Integration token required.

## Why

Default Notion MCP usage often triggers workspace-wide searches and blind `notion-fetch` calls across many pages. Structuring one Notion database with OKF conventions cuts typical retrieval down to **2 turns**:

1. Query the `Active Index` saved view (`mode: "view"`, `filter_properties: "visible"`) to scan `Name`, `Slug`, `Type`, `Status`, `Description`, `Tags`, and `Related`.
2. Call `notion-fetch` in parallel only on the 1–3 pages that actually match.

When you need a portable offline snapshot, export the same database straight into a standard OKF v0.3 directory (`index.md` + `concepts/<slug>.md` with YAML 1.2 frontmatter and rewritten relative links).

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
│   ├── README.md                     # 36-run v2 Notion MCP benchmark report (English)
│   ├── README.ko.md                  # 36-run v2 Notion MCP benchmark report (Korean)
│   ├── dataset.json                  # 30-concept NovaPay test dataset
│   └── results_v2_raw.json           # Per-run latency, call counts, payload & token metrics
├── examples/
│   └── sample-bundle/                # Example exported OKF v0.3 bundle
└── tests/
    └── test_build_bundle.py          # Unit tests for build_bundle.py
```

## Benchmark Summary (v2, 36 runs)

30-page knowledge base × 3 groups × 4 independent questions (single lookup, 2-hop relation, deprecated trap, missing info) × `n=3` repeats (100% accuracy across all 36 runs):

| Condition | Total MCP Calls (12 runs) | Median Calls / Query | Median MCP Payload | Deprecated Fetches | Median Uncached Input |
|---|---:|---:|---:|---:|---:|
| Group A (Plain Wiki + Autonomous Notion Plugin) | 122 | 8.5 | 27.0 KB | 1 | 25,152 |
| Group B (OKF DB + Autonomous, No Skill) | 113 | 8.5 | 38.9 KB | 6 | 36,279 |
| **Group C (OKF DB + `notion-okf` Skill)** | **44 (-64%)** | **3.5** | **19.0 KB (-30% / -51%)** | **0** | **22,420** |

- **Structure + Skill must pair**: Using an OKF DB *without* the skill (Group B) actually performed worse than a plain wiki because repeated DB page fetches include parent schema overhead and hit `deprecated` rows.
- **Scales with warm sessions & workspace size**: Single-question cold starts pay a one-time ~8–10s overhead to load `SKILL.md` and tool schemas; from the second query onward in a session (or on 100+ page workspaces), the **-64% MCP call reduction** translates directly into faster responses and lower token costs.

See [benchmarks/README.md](./benchmarks/README.md) for the per-question breakdown and raw logs.

## Install the Skill

Copy `skills/notion-okf` into your agent's skill directory:

- **Antigravity (workspace)**: `.agents/skills/notion-okf/`
- **Antigravity (global)**: `~/.gemini/config/skills/notion-okf/`
- **Other Agent Skills-compatible tools**: copy `skills/notion-okf/` into your tool's skills folder.

Make sure the Notion MCP plugin (`https://mcp.notion.com/mcp`) is connected.

## Usage

Once the skill is installed, prompt your agent naturally:

- **Bootstrap a new Notion OKF DB**:
  > "Use the `notion-okf` skill to create a new OKF knowledge database in Notion."
- **Query efficiently via MCP**:
  > "Check our OKF Notion database for the auth token refresh policy."
- **Capture a new concept**:
  > "Add this architecture decision to the OKF Notion database."
- **Export to a local OKF bundle**:
  > "Export our OKF Notion database to `./docs/knowledge-bundle` and validate it."

## CLI Reference (`build_bundle.py`)

Requires Python 3.10+ (standard library only, no third-party packages).

```bash
# Build an OKF v0.3 bundle from an exported JSON payload
python skills/notion-okf/scripts/build_bundle.py build \
  --input export.json \
  --output ./my-bundle \
  --title "My Knowledge Bundle"

# Validate an OKF v0.3 bundle
python skills/notion-okf/scripts/build_bundle.py validate ./my-bundle
python skills/notion-okf/scripts/build_bundle.py validate --strict ./my-bundle
```

## Run Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT

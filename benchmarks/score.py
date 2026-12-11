#!/usr/bin/env python3
"""Deterministic scorer for the live Notion MCP retrieval benchmark."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
SKILL_GROUP = "C"


def score_answer(question: dict[str, Any], run: dict[str, Any]) -> dict[str, Any]:
    low = run["answer"].lower()
    missing = [t for t in question.get("must_include", []) if t.lower() not in low]
    any_list = question.get("must_include_any", [])
    any_ok = not any_list or any(t.lower() in low for t in any_list)
    forbidden = [t for t in question.get("must_not_include", []) if t.lower() in low]
    accurate = not missing and any_ok and not forbidden
    dep_ok = question.get("allow_deprecated_fetch", False) or run["deprecated_fetches"] == 0
    budget_ok = run["mcp_calls"] <= question["max_mcp_calls"]
    return {
        "accurate": accurate,
        "dep_ok": dep_ok,
        "budget_ok": budget_ok,
        "passed": accurate and dep_ok and budget_ok,
        "missing": missing,
        "forbidden_hits": forbidden,
    }


def median(rows: list[dict[str, Any]], key: str) -> float:
    return statistics.median(r[key] for r in rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, default=HERE / "questions.json")
    parser.add_argument("--results", type=Path, default=HERE / "results.json")
    parser.add_argument(
        "--require-improvement", action="store_true",
        help="Also require lower median uncached input and wall time than A on the same questions.",
    )
    args = parser.parse_args(argv)

    questions = {q["id"]: q for q in json.loads(args.questions.read_text(encoding="utf-8"))["questions"]}
    runs = json.loads(args.results.read_text(encoding="utf-8"))

    by_group: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in runs:
        by_group[run["group"]].append({**run, **score_answer(questions[run["question"]], run)})

    for group, rows in sorted(by_group.items()):
        for r in rows:
            flags = "".join([
                "" if r["accurate"] else f" missing={r['missing']} forbidden={r['forbidden_hits']}",
                "" if r["dep_ok"] else " deprecated-fetch",
                "" if r["budget_ok"] else f" over-budget(>{questions[r['question']]['max_mcp_calls']})",
            ])
            print(f"{group} {r['question']} {'PASS' if r['passed'] else 'FAIL'} calls={r['mcp_calls']} "
                  f"rounds={r['mcp_rounds']} dep={r['deprecated_fetches']} wall={r['wall_s']}s{flags}")
    print()
    print("group | accurate | strict-pass | calls total/median | rounds | payload KB | uncached in | out tok | wall s | dep")
    for group, rows in sorted(by_group.items()):
        print(
            f"{group} | {sum(r['accurate'] for r in rows)}/{len(rows)} | {sum(r['passed'] for r in rows)}/{len(rows)} | "
            f"{sum(r['mcp_calls'] for r in rows)}/{median(rows, 'mcp_calls'):.1f} | {median(rows, 'mcp_rounds'):.1f} | "
            f"{median(rows, 'mcp_resp_bytes') / 1024:.1f} | {median(rows, 'uncached_in'):.1f} | "
            f"{median(rows, 'out_tok'):.0f} | {median(rows, 'wall_s'):.1f} | {sum(r['deprecated_fetches'] for r in rows)}"
        )

    skill_rows = by_group.get(SKILL_GROUP, [])
    passed = bool(skill_rows) and all(r["passed"] for r in skill_rows)
    if args.require_improvement:
        baseline = by_group.get("A", [])
        counts = Counter(r["question"] for r in skill_rows)
        if counts.keys() != questions.keys() or counts != Counter(r["question"] for r in baseline):
            print("FAIL: A and C need all questions with matching run counts.", file=sys.stderr)
            return 1
        for key in ("uncached_in", "wall_s"):
            before, after = median(baseline, key), median(skill_rows, key)
            improved = after < before
            print(f"{'PASS' if improved else 'FAIL'} median {key}: A={before:g} C={after:g}")
            print(f"     total {key}: A={sum(r[key] for r in baseline):g} C={sum(r[key] for r in skill_rows):g}")
            passed = passed and improved
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())

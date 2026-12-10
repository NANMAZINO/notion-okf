#!/usr/bin/env python3
"""Deterministic scorer for Notion OKF v3 live benchmark runs."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any


def score_answer(question: dict[str, Any], answer: str, mcp_calls: int, deprecated_fetches: int) -> dict[str, Any]:
    low = answer.lower()
    missing = [tok for tok in question.get("must_include", []) if tok.lower() not in low]
    any_list = question.get("must_include_any", [])
    any_ok = True if not any_list else any(tok.lower() in low for tok in any_list)
    forbidden = [tok for tok in question.get("must_not_include", []) if tok.lower() in low]

    dep_ok = question.get("allow_deprecated_fetch", False) or deprecated_fetches == 0
    budget_ok = mcp_calls <= question.get("max_mcp_calls", 99)
    accurate = (not missing) and any_ok and (not forbidden)

    return {
        "id": question["id"],
        "category": question["category"],
        "accurate": accurate,
        "dep_ok": dep_ok,
        "budget_ok": budget_ok,
        "passed": accurate and dep_ok and budget_ok,
        "missing": missing,
        "any_ok": any_ok,
        "forbidden_hits": forbidden,
        "mcp_calls": mcp_calls,
        "deprecated_fetches": deprecated_fetches,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score v3 Notion OKF benchmark runs.")
    parser.add_argument("--questions", type=Path, default=Path(__file__).with_name("questions_v3.json"))
    parser.add_argument("--results", type=Path, default=Path(__file__).with_name("results_v3_raw.json"))
    args = parser.parse_args(argv)

    q_spec = json.loads(args.questions.read_text(encoding="utf-8"))
    q_by_id = {q["id"]: q for q in q_spec["questions"]}
    runs = json.loads(args.results.read_text(encoding="utf-8"))

    scored = []
    for run in runs:
        q = q_by_id[run["question"]]
        res = score_answer(q, run["answer"], run["mcp_calls"], run["deprecated_fetches"])
        res["mcp_rounds"] = run["mcp_rounds"]
        res["wall_s"] = run["wall_s"]
        res["uncached_in"] = run["uncached_in"]
        scored.append(res)

    passed = sum(1 for r in scored if r["passed"])
    accurate = sum(1 for r in scored if r["accurate"])
    total_calls = sum(r["mcp_calls"] for r in scored)
    med_calls = statistics.median(r["mcp_calls"] for r in scored)
    med_rounds = statistics.median(r["mcp_rounds"] for r in scored)
    med_uncached = statistics.median(r["uncached_in"] for r in scored)

    for r in scored:
        status = "PASS" if r["passed"] else "FAIL"
        print(
            f"{r['id']} ({r['category']:31s}) | {status} | calls={r['mcp_calls']} rounds={r['mcp_rounds']} "
            f"dep={r['deprecated_fetches']} wall={r['wall_s']}s uncached={r['uncached_in']}"
            + (f" | missing={r['missing']}" if r["missing"] else "")
            + (f" | forbidden={r['forbidden_hits']}" if r["forbidden_hits"] else "")
        )
    print(
        f"\nSummary: {passed}/{len(scored)} strict-pass, {accurate}/{len(scored)} accurate, "
        f"total_calls={total_calls}, median_calls={med_calls:.1f}, median_rounds={med_rounds:.1f}, "
        f"median_uncached={med_uncached:.0f}"
    )
    return 0 if passed == len(scored) else 1


if __name__ == "__main__":
    sys.exit(main())

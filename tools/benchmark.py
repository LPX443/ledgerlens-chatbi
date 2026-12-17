"""Exact plan + expected refusal checks. A DB failure must fail the run."""

import argparse
import json
from pathlib import Path

from ledger.analytics import analyze
from ledger.data import ROOT, prepare
from ledger.plan import Plan, model_config, parse
from tools.evaluate import CASES


def evaluate(rows, use_model):
    cases = []
    for q, previous, wanted in rows:
        prev = Plan(**previous) if previous is not None else None
        expected = Plan(**wanted).model_dump() if wanted is not None else None
        error = ""
        trace = {}
        try:
            plan, trace = parse(q, prev, use_model)
        except ValueError as exc:
            actual = None
            error = str(exc)
        else:
            analyze(plan)
            actual = plan.model_dump()
        diff = (
            []
            if actual == expected
            else (
                ["应拒绝" if expected is None else "误拒绝"]
                if actual is None or expected is None
                else [k for k in actual if actual[k] != expected[k]]
            )
        )
        cases.append(
            {
                "question": q,
                "previous": previous,
                "expected": expected,
                "actual": actual,
                "diff": diff,
                "error": error,
                "proposal": trace.get("proposed"),
                "note": trace.get("warning", ""),
            }
        )
    n = sum(not c["diff"] for c in cases)
    print(
        ("assisted" if use_model else "rules"),
        n,
        len(rows),
        [c["question"] for c in cases if c["diff"]],
        flush=True,
    )
    return {"matches": n, "total": len(rows), "cases": cases}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "reports/benchmark.json")
    args = p.parse_args()
    prepare()
    config = model_config()
    result = {"model": config[1] if config else None, "sets": {}}
    for key in ("development", "regression", "holdout"):
        rows = (
            [(q, None, f) for q, f in CASES]
            if key == "development"
            else json.loads((ROOT / "benchmarks" / (key + ".json")).read_text("utf-8"))
        )
        print(key, flush=True)
        group = {"rules": evaluate(rows, False)}
        if config:
            group["assisted"] = evaluate(rows, True)
        result["sets"][key] = group
    args.out.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", "utf-8"
    )


if __name__ == "__main__":
    main()

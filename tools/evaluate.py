"""Reproducible end-to-end plan checks, with optional local model comparison."""

import argparse
import json
from contextlib import nullcontext
from pathlib import Path

from ledger.analytics import analyze
from ledger.data import prepare
from ledger.plan import Plan, model_config, parse
from ledger.runtime import serve_model

CASES = [
    ("11月销售额为什么下降？降额最大的三款商品", {"limit": 3, "sort": "fall"}),
    ("10月各渠道订单量", {"month": 10, "group": "channel", "metric": "orders"}),
    (
        "厦门11月哪个品类毛利最高？",
        {"group": "category", "city": "厦门", "metric": "profit", "limit": 1},
    ),
    (
        "九月福州退款额前五款商品",
        {"month": 9, "city": "福州", "metric": "refund", "limit": 5},
    ),
    ("各渠道客单价", {"group": "channel", "metric": "aov"}),
    ("数码品类按城市看净销售额", {"group": "city", "category": "数码"}),
    (
        "8月泉州自营商城商品毛利前三",
        {
            "month": 8,
            "city": "泉州",
            "channel": "自营商城",
            "metric": "profit",
            "limit": 3,
        },
    ),
    (
        "六月电商平台收入增加最多的两款商品",
        {"month": 6, "channel": "电商平台", "sort": "rise", "limit": 2},
    ),
    ("按销售途径拆分营业额", {"group": "channel"}),
    ("顾客一笔交易平均花多少钱", {"metric": "aov"}),
    ("把十月份的营收按售卖地点所在的市分开", {"month": 10, "group": "city"}),
    (
        "哪些单品环比少赚得最多？看前三名",
        {"metric": "profit", "sort": "fall", "limit": 3},
    ),
]


def run(use_model):
    records = []
    for q, fields in CASES:
        expected = Plan(**fields)
        try:
            p, trace = parse(q, use_model=use_model)
            result = analyze(p)
            row = {
                "actual": p.model_dump(),
                "correct": p == expected,
                "trace": trace,
                "summary": result["summary"],
            }
        except ValueError as exc:
            row = {"actual": None, "correct": False, "detail": str(exc)}
        records.append(dict(question=q, expected=expected.model_dump(), **row))
        print(q, row["correct"], flush=True)
    return {
        "matches": sum(r["correct"] for r in records),
        "total": len(records),
        "cases": records,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--port", type=int, default=18834)
    args = parser.parse_args()
    prepare()
    out = {"rules": run(False)}
    with serve_model(args.port, args.cpu) if args.local else nullcontext():
        if model_config():
            out["model"] = model_config()[1]
            out["assisted"] = run(True)
    folder = Path(__file__).resolve().parents[1] / "reports"
    folder.mkdir(exist_ok=True)
    name = "comparison" if "assisted" in out else "rules"
    (folder / (name + ".json")).write_text(
        json.dumps(out, ensure_ascii=False, indent=2), "utf-8"
    )


if __name__ == "__main__":
    main()

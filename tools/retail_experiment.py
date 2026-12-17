"""Aggregate UCI Online Retail (Chen, 2015, CC BY 4.0). Keep raw rows local."""

import argparse
import csv
import hashlib
import io
import json
import sqlite3
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]


def analyze(path, dest):
    with ZipFile(path) as z:
        data = z.read(next(n for n in z.namelist() if n.endswith(".xlsx")))
    book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    rows = book.active.values
    assert list(next(rows)) == [
        "InvoiceNo",
        "StockCode",
        "Description",
        "Quantity",
        "InvoiceDate",
        "UnitPrice",
        "CustomerID",
        "Country",
    ]
    db = sqlite3.connect(":memory:")
    db.execute("create table lines(m text, country text, amount integer)")
    counts, monthly = Counter(), Counter()
    for inv, _, _, qty, dt, price, _, country in rows:
        counts["raw"] += 1
        if not dt or not inv or not country or not qty or not price or price < 0:
            counts["excluded"] += 1
            continue
        month = dt.strftime("%Y-%m")
        pence = int(
            (Decimal(str(price)) * abs(qty) * 100).quantize(
                Decimal(1), rounding=ROUND_HALF_UP
            )
        )
        credit = qty < 0 or str(inv).upper().startswith("C")
        counts["credits" if credit else "sales"] += 1
        amount = -pence if credit else pence
        monthly[month] += amount
        db.execute("insert into lines values (?,?,?)", (month, country, amount))
    book.close()
    assert (
        counts["raw"] == 541909
        and counts["raw"] == counts["sales"] + counts["credits"] + counts["excluded"]
    )
    summary = db.execute("""select m,country,sum(max(amount,0)),sum(max(-amount,0)),sum(amount),count(*)
            from lines group by m,country order by m,country""").fetchall()
    db.close()
    check, changes = Counter(), Counter()
    dest.mkdir(exist_ok=True, parents=True)
    with (dest / "retail.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["月份", "国家或地区", "正向金额", "冲减金额", "净销售额", "明细行数"]
        )
        for month, region, sales, credits, net, total in summary:
            assert net == sales - credits
            check[month] += net
            if month in ("2011-10", "2011-11"):
                changes[region] += net if month == "2011-11" else -net
            w.writerow(
                [
                    month,
                    region,
                    *[f"{i / 100:.2f}" for i in (sales, credits, net)],
                    total,
                ]
            )
    assert dict(monthly) == dict(check)
    before, after = monthly["2011-10"], monthly["2011-11"]
    assert sum(changes.values()) == after - before
    result = {
        "source": "Daqing Chen (2015), Online Retail, UCI, CC BY 4.0",
        "doi": "https://doi.org/10.24432/C5BW33",
        "xlsx_sha256": hashlib.sha256(data).hexdigest(),
        "counts": counts,
        "groups": len(summary),
        "gbp_pence": monthly,
        "change_pence": dict(changes.most_common()),
        "matched_months": len(check),
    }
    (dest / "retail.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", "utf-8"
    )
    print(
        counts,
        len(summary),
        len(check),
        before,
        after,
        changes.most_common(3),
        changes.most_common()[-3:],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("zip", type=Path)
    p.add_argument("--dest", type=Path, default=ROOT / "static")
    args = p.parse_args()
    analyze(args.zip, args.dest)

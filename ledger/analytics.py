"""SQL identifiers are constants. All user-selected values are bound parameters."""

import calendar
import os
import time
from contextlib import closing

import pandas as pd

from .data import connect
from .plan import GROUPS, METRICS, Plan

COLUMNS = {
    "product": "p.product",
    "category": "p.category",
    "city": "s.city",
    "channel": "s.channel",
}
MEASURES = ["sales", "orders", "profit", "refund"]
SELECTS = """SUM(o.paid - o.refunded) AS sales, COUNT(*) AS orders,
       SUM(o.paid - o.refunded - o.cost) AS profit, SUM(o.refunded) AS refund"""
JOIN = """FROM orders o
JOIN shops s ON o.shop = s.shop
JOIN products p ON o.sku = p.sku"""


def compile_sql(plan: Plan, mysql=False):
    dim = COLUMNS[plan.group]
    mark = "%s" if mysql else "?"
    clauses = ["o.status = 'paid'", f"o.sale_date >= {mark}", f"o.sale_date < {mark}"]
    params = [f"2026-{plan.month - 1:02d}-01", f"2026-{plan.month + 1:02d}-01"]
    for k, column in COLUMNS.items():
        val = getattr(plan, k)
        if val:
            clauses.append(f"{column} = {mark}")
            params.append(val)
    where = "\n  AND ".join(clauses)
    sql = f"""SELECT o.sale_date, {dim} AS segment,
       {SELECTS}
{JOIN}
WHERE {where}
GROUP BY o.sale_date, {dim}
ORDER BY o.sale_date, {dim}
LIMIT 700"""
    return sql, params


def finish(row):
    row = {k: int(row[k]) for k in MEASURES}
    row["aov"] = (
        (2 * row["sales"] + row["orders"]) // (2 * row["orders"])
        if row["orders"]
        else None
    )
    return row


def rate(a, b):
    return None if b is None or b <= 0 or a is None else (a - b) / b


def summarize(frame, plan):
    metric = plan.metric
    zero = {k: 0 for k in MEASURES}
    frame = frame.copy()
    frame["month"] = frame["date"].str.slice(5, 7).astype(int)
    frame["day"] = frame["date"].str.slice(-2).astype(int)
    monthly = frame.groupby("month")[MEASURES].sum().to_dict("index")
    current, prior = [
        finish(monthly.get(m, zero)) for m in (plan.month, plan.month - 1)
    ]
    daily = frame.groupby(["month", "day"])[MEASURES].sum().to_dict("index")
    series = [
        [
            finish(daily.get((m, d), zero))[metric]
            for d in range(1, calendar.monthrange(2026, m)[1] + 1)
        ]
        for m in (plan.month, plan.month - 1)
    ]
    segments = frame.groupby(["month", "segment"])[MEASURES].sum().to_dict("index")
    ranking = []
    for name in sorted(frame["segment"].unique()):
        a, b = (
            finish(segments.get((m, name), zero))[metric]
            for m in (plan.month, plan.month - 1)
        )
        delta = None if a is None or b is None else a - b
        ranking.append(
            {"name": name, "value": a, "before": b, "delta": delta, "rate": rate(a, b)}
        )
    key = "value" if plan.sort == "value" else "delta"
    sign = 1 if plan.sort == "fall" else -1
    ranking.sort(key=lambda x: (x[key] is None, sign * (x[key] or 0), x["name"]))
    focus = [
        s
        for s in ranking
        if plan.sort == "value" or (s["delta"] is not None and s["delta"] * sign < 0)
    ]
    focus = focus[: plan.limit or len(focus)]
    return {
        "current": current,
        "prior": prior,
        "series": series,
        "rows": ranking,
        "focus": [x["name"] for x in focus],
    }


def money(value, metric):
    if value is None:
        return "无基数"
    return f"{value:,} 单" if metric == "orders" else f"¥{value / 100:,.2f}"


def explain(result, plan):
    k = plan.metric
    a, b = result["current"][k], result["prior"][k]
    pct = rate(a, b)
    if not result["rows"]:
        return "筛选组合没有匹配订单，请更换条件。"
    if pct is None:
        change = "上月无可比基数"
    elif a == b:
        change = "与上月持平"
    else:
        change = f"环比{'增加' if pct > 0 else '减少'} {money(abs(a - b), k)}（{abs(pct):.1%}）"
    text = f"{plan.month} 月{METRICS[k]} {money(a, k)}，{change}。"
    if not result["focus"]:
        return text + "没有符合所选变化方向的分组。"
    selected = [r for r in result["rows"] if r["name"] in result["focus"]]
    first = selected[0]
    if len(result["rows"]) == 1:
        return text
    if plan.sort == "value":
        return (
            text
            + f"{first['name']}排名第一，{METRICS[k]}为 {money(first['value'], k)}。"
        )
    direction = "减少" if plan.sort == "fall" else "增加"
    if k == "aov":
        return (
            text
            + f"{first['name']}的客单价{direction}最多，较上月{direction} {money(abs(first['delta']), k)}。"
        )
    subtotal = sum(r["delta"] for r in selected)
    other = a - b - subtotal
    label = (
        "、".join(r["name"] for r in selected)
        if len(selected) <= 3
        else f"选中的 {len(selected)} 个分组"
    )
    text += (
        label
        + ("合计" if len(selected) > 1 else "")
        + direction
        + " "
        + money(abs(subtotal), k)
    )
    if len(selected) == len(result["rows"]):
        return text + "。"
    if other == 0:
        return text + "，其余分组合计持平。"
    return (
        text
        + f"，其余{GROUPS[plan.group]}净{'增' if other > 0 else '减'} {money(abs(other), k)}。"
    )


def analyze(plan):
    start = time.perf_counter()
    mysql = bool(os.getenv("BI_MYSQL_HOST"))
    sql, params = compile_sql(plan, mysql)
    with closing(connect()) as db, closing(db.cursor()) as cur:
        cur.execute(sql, params)
        data = cur.fetchall()
    if not data:
        raise ValueError("这组筛选条件没有匹配订单，请尝试清空筛选。")
    if len(data) >= 700:
        raise ValueError("超出查询预算，请缩小筛选范围。")
    frame = pd.DataFrame(data, columns=["date", "segment", *MEASURES])
    for col in MEASURES:
        frame[col] = frame[col].astype("int64")
    result = summarize(frame, plan)
    return {
        **result,
        "plan": plan.model_dump(),
        "summary": explain(result, plan),
        "sql": sql,
        "params": params,
        "engine": "MySQL" if mysql else "SQLite",
        "count": len(data),
        "elapsed": round((time.perf_counter() - start) * 1000),
    }

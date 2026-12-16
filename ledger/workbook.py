"""Recompute the selected plan instead of trusting values from the browser."""

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .data import DESCRIPTIONS
from .plan import GROUPS, METRICS, SORTS


def amount(n, k):
    return n if k == "orders" or n is None else n / 100


def make(data):
    book = Workbook()
    book.remove(book.active)
    p = data["plan"]
    met = p["metric"]
    m = p["month"]
    unit = "单" if met == "orders" else "元"
    cash = '#,##0.00;[Red](#,##0.00);"-"'
    count = '#,##0;[Red](#,##0);"-"'
    percent = "+0.0%;[Red]-0.0%;0.0%"
    fmt = count if met == "orders" else cash

    def sheet(name, widths, heading, headers, description):
        s = book.create_sheet(name)
        s.sheet_view.showGridLines = False
        for i, w in enumerate(widths, 1):
            s.column_dimensions[get_column_letter(i)].width = w
        for i, (text, fill, fg, size) in enumerate(
            [(heading, "182C4B", "FFFFFF", 15), (description, "E5EFF9", "25405D", 10)],
            1,
        ):
            s.merge_cells(
                start_row=i, end_row=i, start_column=1, end_column=len(widths)
            )
            cell = s.cell(i, 1, text)
            cell.fill = PatternFill("solid", fgColor=fill)
            cell.font = Font(name="Microsoft YaHei", bold=i == 1, size=size, color=fg)
            cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
            s.row_dimensions[i].height = 36 if i == 1 else 60
        s.append(headers)
        for c in s[3]:
            c.fill = PatternFill("solid", fgColor="335CCD")
            c.font = Font(name="Microsoft YaHei", bold=True, color="FFFFFF")
            c.alignment = Alignment(vertical="center", indent=1)
        s.row_dimensions[3].height = 25
        s.freeze_panes = "B4"
        s.sheet_properties.pageSetUpPr.fitToPage = True
        s.page_setup.fitToWidth = 1
        s.page_setup.fitToHeight = 1
        return s

    def add(s, items, formats):
        s.append(items)
        n = s.max_row
        s.row_dimensions[n].height = 24
        for c, style in zip(s[n], formats, strict=True):
            if c.data_type == "f":
                raise ValueError("Unexpected formula")
            c.fill = PatternFill("solid", fgColor="F1F5FA" if n % 2 == 0 else "FFFFFF")
            c.font = Font(name="Microsoft YaHei", size=10, color="183556")
            c.alignment = Alignment(
                horizontal="right" if style else "left",
                vertical="center",
                indent=1,
                wrap_text=not style,
            )
            if style:
                c.number_format = style

    title = f"LedgerLens   /   2026 年 {m} 月经营分析   ·   合成数据"
    scope = (
        "、".join(p[k] for k in ("city", "channel", "category", "product") if p[k])
        or "全店"
    )
    summary = sheet(
        "经营概览",
        [24, 23, 23, 23, 23],
        title,
        ["核心指标", f"{m} 月", f"{m - 1} 月", "变化额", "环比"],
        scope + "    " + data["summary"],
    )
    for k, label in METRICS.items():
        a, b = amount(data["current"][k], k), amount(data["prior"][k], k)
        fx = count if k == "orders" else cash
        add(
            summary,
            [
                label + ("（单）" if k == "orders" else "（元）"),
                a,
                b,
                a - b if a is not None and b is not None else None,
                (a - b) / b if a is not None and b and b > 0 else None,
            ],
            [None, fx, fx, fx, percent],
        )
    detail = sheet(
        "分组明细",
        [20, 22, 22, 22, 18, 19],
        f"{scope}   /   {METRICS[met]}（{unit}）   ·   {SORTS[p['sort']]}",
        [GROUPS[p["group"]], f"{m} 月", f"{m - 1} 月", "变化额", "环比", "本次选中"],
        "列出全部分组，最后一列标记符合本次排名条件的项目。" + DESCRIPTIONS[met],
    )
    for row in data["rows"]:
        add(
            detail,
            [
                row["name"],
                *[amount(row[key], met) for key in ("value", "before", "delta")],
                row["rate"],
                "是" if row["name"] in data["focus"] else "否",
            ],
            [None, fmt, fmt, fmt, percent, None],
        )
    detail.auto_filter.ref = f"A3:F{detail.max_row}"
    days = sheet(
        "逐日趋势",
        [24, 30, 30],
        METRICS[met] + "日趋势（" + unit + "）",
        ["月内日期", f"{m} 月", f"{m - 1} 月"],
        "两个完整自然月按日序对照。空白表示无对应日期或客单价缺少分母。",
    )
    for i in range(max(map(len, data["series"]))):
        add(
            days,
            [
                f"{i + 1} 日",
                *[amount(a[i], met) if i < len(a) else None for a in data["series"]],
            ],
            [None, fmt, fmt],
        )
    trace = sheet(
        "查询依据",
        [22, 100],
        "统计口径与查询依据",
        ["项目", "说明"],
        "数据为固定种子生成的 2026 年模拟订单。金额按分汇总，导出时换算为元。",
    )
    for key, label in METRICS.items():
        add(trace, [label, DESCRIPTIONS[key]], [None, None])
    add(trace, ["绑定参数", ", ".join(data["params"])], [None, None])
    add(trace, ["只读 SQL", data["sql"]], [None, None])
    trace.row_dimensions[trace.max_row].height = 295
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()

"""Build a self-contained GitHub Pages site from a newly seeded demo ledger."""

import argparse
import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

from ledger import analytics, data, plan

SOURCE = "https://github.com/LPX443/ledgerlens-chatbi"
ROOT = data.ROOT


def build(output, modules):
    if output.exists() and any(p.name != ".git" for p in output.iterdir()):
        raise SystemExit("Choose a new or empty output directory.")
    output.mkdir(parents=True, exist_ok=True)
    (output / ".nojekyll").touch()
    shutil.copytree(ROOT / "static", output / "static")
    vendor = output / "static/vendor"
    for lib, files in {
        "sql.js": ["sql-wasm.js", "sql-wasm.wasm"],
        "exceljs": ["exceljs.min.js"],
    }.items():
        package = modules / lib
        for name in files:
            shutil.copyfile(package / "dist" / name, vendor / name)
        shutil.copyfile(package / "LICENSE", vendor / (lib + "-license.txt"))
    for name in ["demo.js", "export.js"]:
        shutil.copyfile(ROOT / "pages" / name, output / name)

    # Never read a configured database or anything under .local for a public build.
    with closing(sqlite3.connect(output / "orders.sqlite")) as db:
        data.seed(db)
        count = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        if count != 23366:
            raise RuntimeError("Unexpected order count")
    metadata = {
        **plan.metadata(),
        "model": None,
        "db": "SQLite（浏览器）",
        "columns": analytics.COLUMNS,
        "select": analytics.SELECTS,
        "join": analytics.JOIN,
        "rules": {
            "guards": plan.GUARDS,
            "metric": plan.METRIC_RULES,
            "group": plan.GROUP_RULES,
            "fall": plan.FALL,
            "rise": plan.RISE,
            "numbers": plan.NUMBER,
            "block": plan.BLOCK,
            "out": plan.OUT,
            "help": plan.HELP,
            "unclear": plan.UNCLEAR,
        },
    }
    (output / "meta.json").write_text(json.dumps(metadata, ensure_ascii=False), "utf8")
    template = (ROOT / "static/index.html").read_text("utf8")
    scripts = """
<script defer src="static/vendor/sql-wasm.js"></script>
<script defer src="demo.js"></script>
<script defer src="export.js"></script>
"""
    html = template.replace('"/static/', '"static/').replace(
        '<script defer src="static/app.js">',
        scripts + '<script defer src="static/app.js">',
    )
    html = html.replace(
        'class="branddesc">智能问数', 'class="branddesc">ChatBI 在线演示'
    )
    html = html.replace(
        '<button id="source"',
        f'<a class="source-link" href="{SOURCE}" target="_blank" rel="noopener">GitHub 源码 ↗</a>\n <button id="source"',
    )
    html = html.replace(
        '<div id="result" hidden>',
        '<p id="loading" role="status">正在载入 23,366 笔模拟订单…</p><div id="result" hidden>',
    )
    html = html.replace(
        "<footer>",
        f'<footer><a href="{SOURCE}/blob/main/reports/comparison.json" target="_blank" rel="noopener">Qwen3 本地评测记录 ↗</a>　',
    )
    (output / "index.html").write_text(html, "utf8")
    (output / "static/index.html").unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--modules", type=Path, default=ROOT / "node_modules")
    args = parser.parse_args()
    build(args.output.resolve(), args.modules.resolve())

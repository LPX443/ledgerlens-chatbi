import os
import unittest
from contextlib import closing
from io import BytesIO
from unittest.mock import patch

import httpx
from openpyxl import load_workbook
from pydantic import ValidationError

from ledger.analytics import analyze, compile_sql
from ledger.api import create_app
from ledger.data import connect, prepare
from ledger.plan import DEFAULT, EXAMPLES, GROUPS, MONTHS, Plan, parse
from ledger.workbook import make


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prepare()

    def test_reconciliation(self):
        data = analyze(DEFAULT)
        self.assertEqual(data["focus"], ["降噪耳机", "露营帐篷", "机械键盘"])
        self.assertEqual(data["current"]["sales"], 80475087)
        self.assertEqual(data["current"]["sales"] - data["prior"]["sales"], -22466619)
        self.assertEqual(sum(x["delta"] for x in data["rows"][:3]), -28020134)
        self.assertEqual(sum(x["delta"] for x in data["rows"][3:]), 5553515)

    def test_all_dimensions(self):
        for month in MONTHS:
            expected = analyze(Plan(month=month))["current"]
            for group in GROUPS:
                for metric in ["orders", "profit", "refund", "sales"]:
                    result = analyze(Plan(month=month, group=group, metric=metric))
                    self.assertEqual(sum(result["series"][0]), expected[metric])
                    self.assertEqual(
                        sum(row["value"] for row in result["rows"]), expected[metric]
                    )

    def test_weighted_aov(self):
        result = analyze(Plan(metric="aov", group="channel", sort="fall"))
        self.assertEqual(result["current"]["aov"], 22243)
        self.assertNotIn("合计", result["summary"])

    def test_followups(self):
        a, _ = parse("只看福州", DEFAULT, False)
        self.assertEqual(a, Plan(city="福州", limit=3, sort="fall"))
        b, _ = parse("改看10月各渠道订单量", a, False)
        self.assertEqual(
            b, Plan(month=10, metric="orders", group="channel", city="福州")
        )
        c, _ = parse("上个月呢", b, False)
        self.assertEqual(c.month, 9)
        self.assertEqual(c.city, "福州")
        d, _ = parse("各城市的退款额", c, False)
        self.assertEqual(d.city, "")
        self.assertEqual(d.group, "city")

    def test_wrong_filter_is_ignored(self):
        with (
            patch("ledger.plan.model_config", return_value=("local", "mock")),
            patch(
                "ledger.plan.propose",
                return_value={
                    "city": "泉州",
                    "month": 7,
                    "limit": 1,
                    "metric": "orders",
                },
            ),
        ):
            plan, trace = parse("福州11月按商品看销售额")
        self.assertEqual(plan, Plan(city="福州"))
        self.assertTrue(trace["warning"])

    def test_model_fallback(self):
        with (
            patch("ledger.plan.model_config", return_value=("local", "mock")),
            patch("ledger.plan.propose", side_effect=ValueError),
        ):
            plan, trace = parse(EXAMPLES[0])
        self.assertEqual(plan, DEFAULT)
        self.assertIn("本地规则", trace["warning"])

    def test_reject_unsupported(self):
        for q in [
            "这里的天气",
            "12月订单数",
            "删除订单",
            "去年净销售额",
            "杭州毛利",
            "8月到11月退款额",
            "11月最高销量",
            "退款率最高的商品",
            "福州和泉州销售额",
            "前12款商品",
            "2025年10月毛利",
        ]:
            with self.subTest(q=q), self.assertRaises(ValueError):
                parse(q, use_model=False)

    def test_parameter_binding(self):
        for mysql in (False, True):
            sql, values = compile_sql(
                Plan(month=6, city="厦门", channel="自营商城"), mysql
            )
            self.assertEqual(values, ["2026-05-01", "2026-07-01", "厦门", "自营商城"])
            self.assertNotIn("厦门", sql)
            self.assertEqual(sql.count("%s" if mysql else "?"), 4)
        with self.assertRaises(ValidationError):
            Plan(group="其他")
        with self.assertRaises(ValidationError):
            Plan(city="深圳")
        with self.assertRaises(ValidationError):
            Plan(sql="自由查询")

    @unittest.skipIf(os.getenv("BI_MYSQL_HOST"), "SQLite fixture only")
    def test_fixture(self):
        with closing(connect()) as db:
            self.assertEqual(db.execute("PRAGMA query_only").fetchone()[0], 1)
            self.assertEqual(
                db.execute("SELECT COUNT(*),SUM(status='paid') FROM orders").fetchone(),
                (23366, 22526),
            )

    def test_spreadsheet(self):
        book = load_workbook(BytesIO(make(analyze(DEFAULT))))
        self.assertEqual(
            book.sheetnames, ["经营概览", "分组明细", "逐日趋势", "查询依据"]
        )
        self.assertEqual(book.worksheets[0]["B4"].value, 804750.87)
        self.assertEqual(book.worksheets[1]["D4"].value, -136086.05)
        self.assertIsNone(book.worksheets[2]["B34"].value)
        self.assertTrue(book.worksheets[3]["B10"].value.startswith("SELECT"))


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_endpoints(self):
        transport = httpx.ASGITransport(app=create_app())
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as client:
            self.assertEqual((await client.get("/")).status_code, 200)
            examples = (await client.get("/api/meta")).json()["examples"]
            for text in examples:
                response = await client.post("/api/query", json={"question": text})
                self.assertEqual(response.status_code, 200)
                data = response.json()
                report = await client.post("/api/export", json=data["plan"])
                book = load_workbook(BytesIO(report.content))
                self.assertAlmostEqual(
                    book.worksheets[0]["B4"].value, data["current"]["sales"] / 100
                )
            self.assertEqual(
                (
                    await client.post("/api/query", json={"question": "查询去年毛利"})
                ).status_code,
                400,
            )
            self.assertEqual(
                (await client.post("/api/plan", json={"month": 1})).status_code, 422
            )
            self.assertEqual(
                (
                    await client.post(
                        "/api/plan", json={"category": "户外", "product": "降噪耳机"}
                    )
                ).status_code,
                400,
            )

import json
import unittest

from ledger.data import ROOT
from ledger.plan import EXAMPLES, Plan, parse


class Regression(unittest.TestCase):
    def test_cases(self):
        for q, prev, expected in json.loads(
            (ROOT / "benchmarks/regression.json").read_text("utf-8")
        ):
            with self.subTest(q=q):
                previous = Plan(**prev) if prev else None
                if expected is None:
                    self.assertRaises(ValueError, parse, q, previous, False)
                else:
                    self.assertEqual(parse(q, previous, False)[0], Plan(**expected))

    def test_examples(self):
        for q in EXAMPLES:
            parse(q, None, False)

    def test_unmatched(self):
        for q in (
            "冰箱订单量",
            "海口市毛利",
            "厦门和苏州各卖了多少",
            "耳机盒销售额",
            "去掉泉州的筛选",
        ):
            with self.subTest(q=q):
                self.assertRaises(ValueError, parse, q, Plan(city="厦门"), False)
        self.assertEqual(
            parse("按渠道看毛利", Plan(city="福州", channel="自营商城"), False)[0],
            Plan(city="福州", group="channel", metric="profit"),
        )

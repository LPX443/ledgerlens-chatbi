"""A deterministic single-SKU order ledger. No customer identifiers."""

import calendar
import os
import random
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.getenv("BI_DATA", ROOT / ".local")).resolve()
FILE = HOME / "orders-v1.sqlite"
CITIES = ["福州", "厦门", "泉州"]
CHANNELS = ["自营商城", "电商平台", "线下门店"]
CATEGORIES = ["数码", "家居", "户外"]
# Product name, category, unit price in yuan, cost in yuan, orders/day, November demand ratio.
CATALOG = [
    ("降噪耳机", "数码", 459, 280, 16, 0.55),
    ("机械键盘", "数码", 359, 218, 11, 0.68),
    ("便携音箱", "数码", 269, 160, 10, 1.28),
    ("充电宝", "数码", 139, 89, 13, 1.05),
    ("护眼台灯", "家居", 289, 175, 11, 1.12),
    ("恒温水壶", "家居", 179, 108, 9, 1.29),
    ("收纳箱", "家居", 79, 48, 12, 1.13),
    ("露营帐篷", "户外", 599, 408, 7, 0.46),
    ("折叠椅", "户外", 149, 95, 8, 0.81),
    ("保温杯", "户外", 119, 62, 11, 1.63),
]
PRODUCTS = [p[0] for p in CATALOG]
SHOPS = [
    (i * 3 + j + 1, c, k) for i, c in enumerate(CITIES) for j, k in enumerate(CHANNELS)
]
MONTHS = list(range(6, 12))
DESCRIPTIONS = {
    "sales": "净销售额 = 支付金额 − 退款金额，退款计入原订单月份。",
    "orders": "已支付订单数，含后续全额退款的订单。每单只含一种商品。",
    "profit": "商品毛利 = 净销售额 − 留存商品成本。退货成本已冲回，不计运费和营销费用。",
    "refund": "退款额按原下单日期归集，样例仅含整单退款。",
    "aov": "客单价 = 净销售额 ÷ 已支付订单数。分组客单价不可直接相加。",
}
SCHEMA = [
    """CREATE TABLE products (sku INTEGER PRIMARY KEY, product VARCHAR(40) NOT NULL, category VARCHAR(20) NOT NULL)""",
    """CREATE TABLE shops (shop INTEGER PRIMARY KEY,city VARCHAR(20) NOT NULL,channel VARCHAR(20) NOT NULL)""",
    """CREATE TABLE orders (
 order_id INTEGER PRIMARY KEY, sale_date VARCHAR(10) NOT NULL,
 sku INTEGER NOT NULL, shop INTEGER NOT NULL, status VARCHAR(12) NOT NULL,
 units INTEGER NOT NULL, paid INTEGER NOT NULL, refunded INTEGER NOT NULL, cost INTEGER NOT NULL,
 FOREIGN KEY (sku) REFERENCES products(sku), FOREIGN KEY (shop) REFERENCES shops(shop))""",
    "CREATE INDEX sale_dates ON orders(sale_date,shop,sku)",
]


def generate():
    rng = random.Random(20261215)
    n = 0
    for m, multiplier in zip(range(5, 12), [0.84, 0.94, 0.91, 0.99, 1.04, 1.15, 1.10]):
        for d in range(1, calendar.monthrange(2026, m)[1] + 1):
            weekday = calendar.weekday(2026, m, d)
            seasonal = (1.19 if weekday >= 5 else 0.94) * rng.uniform(0.86, 1.13)
            if (m, d) in [(6, 18), (10, 1), (11, 11)]:
                seasonal *= 1.66
            for k, (_, _, price, cost, demand, november) in enumerate(CATALOG, 1):
                volume = demand * multiplier * seasonal * (november if m == 11 else 1)
                for _ in range(round(volume * rng.uniform(0.69, 1.31))):
                    n += 1
                    city = rng.choices(range(3), weights=[42, 36, 22])[0]
                    channel = rng.choices(range(3), weights=[32, 46, 22])[0]
                    qty = rng.choices([1, 2, 3], weights=[87, 11, 2])[0]
                    paid = price * qty * rng.choice([90, 93, 95, 98, 100])
                    if m == 11 and channel == 1:
                        paid = paid * 96 // 100
                    cancelled = rng.random() < 0.035
                    returned = rng.random() < (0.113 if m == 11 and k == 1 else 0.042)
                    yield (
                        n,
                        f"2026-{m:02}-{d:02}",
                        k,
                        city * 3 + channel + 1,
                        "cancelled" if cancelled else "paid",
                        qty,
                        0 if cancelled else paid,
                        paid if returned and not cancelled else 0,
                        0 if cancelled or returned else cost * qty * 100,
                    )


def seed(db, mysql=False):
    mark = "%s" if mysql else "?"
    cur = db.cursor()
    for sql in SCHEMA:
        cur.execute(sql)
    for table, rows, size in [
        ("products", [(i, *r[:2]) for i, r in enumerate(CATALOG, 1)], 3),
        ("shops", SHOPS, 3),
        ("orders", list(generate()), 9),
    ]:
        cur.executemany(
            f"INSERT INTO {table} VALUES (" + ",".join([mark] * size) + ")", rows
        )
    db.commit()
    cur.close()


def prepare():
    if os.getenv("BI_MYSQL_HOST"):
        return
    HOME.mkdir(exist_ok=True, parents=True)
    if not FILE.exists():
        tmp = FILE.with_suffix(f".{os.getpid()}.tmp")
        db = sqlite3.connect(tmp)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            seed(db)
        finally:
            db.close()
        tmp.replace(FILE)


def mysql_connect(loader=False):
    import pymysql

    return pymysql.connect(
        host=os.environ["BI_MYSQL_HOST"],
        port=int(os.getenv("BI_MYSQL_PORT", "3306")),
        database="ledger",
        user="loader" if loader else "analyst",
        password=os.environ["LOADER_PASSWORD" if loader else "ANALYST_PASSWORD"],
        charset="utf8mb4",
        connect_timeout=5,
        read_timeout=8,
        write_timeout=15,
        autocommit=False,
    )


def connect():
    if os.getenv("BI_MYSQL_HOST"):
        db = mysql_connect()
        with db.cursor() as cur:
            cur.execute("SET SESSION MAX_EXECUTION_TIME=4000")
            cur.execute("START TRANSACTION READ ONLY")
        return db
    db = sqlite3.connect(FILE.as_uri() + "?mode=ro", uri=True, timeout=3)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    return db


if __name__ == "__main__":
    if os.getenv("BI_MYSQL_HOST"):
        with mysql_connect(True) as db, db.cursor() as cur:
            cur.execute("SHOW TABLES LIKE 'orders'")
            if cur.fetchone():
                cur.execute("SELECT COUNT(*) FROM orders")
                if cur.fetchone()[0] != sum(1 for _ in generate()):
                    raise RuntimeError("Unexpected ledger. Check seed volume.")
            else:
                seed(db, True)
    else:
        prepare()

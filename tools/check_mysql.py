"""Exercise the actual container network and database account."""

import json
from contextlib import closing
from io import BytesIO
from urllib.request import Request, urlopen

from openpyxl import load_workbook

from ledger.data import connect


def send(path, payload):
    req = Request(
        "http://127.0.0.1:8720/api/" + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=10) as response:
        return response.read()


with closing(connect()) as db, db.cursor() as cur:
    cur.execute("SHOW GRANTS")
    grants = [item[0].upper() for item in cur.fetchall()]
    assert any(g.startswith("GRANT SELECT ON") for g in grants)
    assert all(g.startswith(("GRANT USAGE ON", "GRANT SELECT ON")) for g in grants)
    cur.execute("SELECT COUNT(*), SUM(status='paid') FROM orders")
    assert cur.fetchone() == (23366, 22526)
    cur.execute("SELECT VERSION()")
    print("MySQL", cur.fetchone()[0], "read-only analyst and 23,366 orders verified")

result = json.loads(send("query", {"question": "11月销售额下降最多的三款商品"}))
assert result["engine"] == "MySQL"
assert result["current"]["sales"] - result["prior"]["sales"] == -22466619
assert result["focus"] == ["降噪耳机", "露营帐篷", "机械键盘"]
city = json.loads(send("query", {"question": "只看厦门", "previous": result["plan"]}))
assert city["plan"]["city"] == "厦门" and city["plan"]["limit"] == 3
book = load_workbook(BytesIO(send("export", city["plan"])))
assert len(book.worksheets) == 4
assert book.worksheets[0]["B4"].value == city["current"]["sales"] / 100
print("Month reconciliation, filtered followup and four-sheet XLSX verified")

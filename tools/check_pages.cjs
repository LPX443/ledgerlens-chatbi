// Usage: node tools/check_pages.cjs http://127.0.0.1:8080/
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const ExcelJS = require("exceljs");
const snapshot = require("../static/recheck.json");
async function main() {
  const browser = await chromium.launch({
    channel:
      process.env.BROWSER_CHANNEL === "bundled" ? undefined : process.env.BROWSER_CHANNEL || "chrome",
    headless: true,
  });
  try {
    const page = await browser.newPage({ acceptDownloads: true });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(process.argv[2] || "http://127.0.0.1:8080/");
    await page.waitForSelector("#trend canvas");
    for (const group of Object.values(snapshot.sets)) {
      const cases = group.rules.cases;
      const results = await page.evaluate(async (cases) => {
        const output = [];
        for (const { question, previous } of cases) {
          try {
            const r = await window.ledgerDemo("query", {
              question,
              previous: previous ? { ...meta.base, ...previous } : null,
            });
            output.push(r.plan);
          } catch {
            output.push(null);
          }
        }
        return output;
      }, cases);
      assert.deepEqual(
        results,
        cases.map((r) => r.actual),
      );
    }
    await page.fill("#input", "三明市11月的销售额是多少？");
    await page.click("#submit");
    await page.waitForSelector("#error");
    assert.equal(await page.isVisible("#result"), false);
    await page.getByText("评测报告", { exact: true }).click();
    await page.waitForSelector("#items details");
    assert.equal(await page.locator("#items details").count(), 20);
    await page.check("#wrong");
    assert.equal(await page.locator("#items details").count(), 1);
    await page.getByText("表格分析", { exact: true }).click();
    await page.click("#sample");
    await page.waitForSelector("#graph canvas");
    assert.match(await page.textContent("#stats"), /1,461,756.25/);
    await page.selectOption("#choice", "2011-10");
    assert.match(await page.textContent("#stats"), /1,070,704.67/);
    await page.setViewportSize({ width: 375, height: 825 });
    await page
      .waitForFunction(() => document.documentElement.scrollWidth === 375, undefined, { timeout: 3000 })
      .catch(async () => {
        const overflow = await page.evaluate(() =>
          [...document.querySelectorAll("body *")]
            .filter((n) => n.getBoundingClientRect().right > 376)
            .map((n) => [n.tagName, n.id, n.getBoundingClientRect().right])
            .slice(0, 6),
        );
        throw Error("Mobile layout overflow " + JSON.stringify(overflow));
      });
    const requests = [];
    page.on("request", (r) => {
      if (/^https?:/.test(r.url())) requests.push(r.url());
    });
    const file = async (name, buffer) =>
      page.setInputFiles("#file", { name, mimeType: "application/octet-stream", buffer });
    await file(
      "test.csv",
      Buffer.from('地区,商品,销售额\n"福州,市",苹果,100\n厦门,橙,20\n泉州,橙,130\n"福州,市",橙,14'),
    );
    await page.waitForFunction(() =>
      document.getElementById("fileInfo").textContent.includes("test.csv"),
    );
    const wait = page.waitForEvent("download");
    await page.fill(
      "#prompt",
      "帮我找出销售额最高的五个商品，分析各个地区的销售差异，并生成 Excel 报告。",
    );
    await page.press("#prompt", "Enter");
    const result = new ExcelJS.Workbook();
    await result.xlsx.readFile(await (await wait).path());
    assert.equal(result.getWorksheet("分组结果").getCell("C2").value, 164);
    assert.equal(result.getWorksheet("分组对比").getCell("C3").value, 114);
    const book = new ExcelJS.Workbook();
    book.addWorksheet("公式").addRows([
      ["地区", "金额"],
      ["福建", { formula: "1+2", result: 3 }],
    ]);
    book.addWorksheet("常规").addRows([
      ["地区", "销售额"],
      ["泉州", 1000],
      ["厦门", 2000],
    ]);
    await file("test.xlsx", await book.xlsx.writeBuffer());
    await page.waitForSelector("#message");
    assert.match(await page.textContent("#message"), /公式/);
    await page.selectOption("#sheet", "1");
    await page.waitForSelector("#results");
    assert.match(await page.textContent("#stats"), /3,000/);
    await page.click("#clear");
    assert.equal(await page.textContent("#values"), "");
    assert.deepEqual(requests, []);
    assert.deepEqual(errors, []);
    console.log("OK: 44 plans, evaluation, mobile layout, UCI, CSV and multi-sheet XLSX roundtrip");
  } finally {
    await browser.close();
  }
}
main().catch((e) => {
  if (process.env.GITHUB_ACTIONS) {
    const detail = String(e.stack || e)
      .replace(/%/g, "%25")
      .replace(/[\r\n]+/g, " ")
      .slice(0, 1400);
    console.log("::error title=Browser check::" + detail);
  }
  console.error(e);
  process.exitCode = 1;
});

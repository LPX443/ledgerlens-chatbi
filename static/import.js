"use strict";
const $ = (id) => document.getElementById(id);
const MAX = 20000,
  money = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 6 });
let workbook,
  rows,
  headers,
  numeric,
  output,
  chart,
  filename,
  source,
  epoch = 0;
const value = (id) => $(id).value,
  set = (id, x) => {
    $(id).textContent = x;
  };
const check = (ok, msg) => {
  if (!ok) throw Error(msg);
};
function problem(e) {
  $("message").hidden = false;
  set("message", e.message);
  $("results").hidden = $("secondary").hidden = true;
  output = null;
}
function options(id, items) {
  $(id).replaceChildren(...items.map(([v, t]) => new Option(t, String(v))));
}
function reset() {
  epoch++;
  rows = workbook = headers = numeric = output = null;
  $("work").hidden = $("results").hidden = $("secondary").hidden = $("message").hidden = true;
  $("empty").hidden = false;
  $("file").value = "";
  $("prompt").value = "";
  if (chart) chart.clear();
  for (const el of document.querySelectorAll(".fields select,#ask input,#ask button"))
    el.disabled = false;
  for (const id of [
    "compareRows",
    "secondTitle",
    "secondInfo",
    "compareLabel",
    "compareMetric",
    "fileInfo",
    "schema",
    "hint",
    "caption",
    "values",
    "stats",
    "label",
    "measure",
    "sheet",
    "dim",
    "value",
    "filter",
    "choice",
  ])
    $(id).replaceChildren();
  $("prompt").placeholder = "";
}
// RFC 4180 style double quoting, including line breaks inside quoted fields.
function readCsv(bytes) {
  let raw;
  try {
    raw = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    raw = new TextDecoder("gb18030", { fatal: true }).decode(bytes);
  }
  const data = [];
  let row = [],
    quoted = false,
    closed = false,
    field = "",
    cells = 0;
  for (let i = 0; i <= raw.length; i++) {
    const ch = i === raw.length ? "\n" : raw[i];
    if (quoted) {
      if (ch !== '"') field += ch;
      else if (raw[i + 1] === '"') {
        field += '"';
        i++;
      } else {
        quoted = false;
        closed = true;
      }
    } else if (ch === "," || ch === "\n" || ch === "\r") {
      row.push(field.trim());
      field = "";
      closed = false;
      check(row.length <= 60 && ++cells <= 300001 + 60, "表格列数或单元格数量超过限制。");
      if (ch !== ",") {
        if (row.some(Boolean)) data.push(row);
        row = [];
        if (ch === "\r" && raw[i + 1] === "\n") i++;
        check(data.length <= MAX + 1, "最多处理 20,000 行数据。");
      }
    } else if (ch === '"' && !field && !closed) quoted = true;
    else {
      check(!closed && ch !== '"', "CSV 引号不完整，请重新导出。");
      field += ch;
    }
  }
  check(!quoted, "CSV 引号没有闭合。");
  return data;
}
function sheetData(sheet) {
  check(
    sheet.columnCount <= 60 &&
      sheet.rowCount <= MAX + 1 &&
      (sheet.rowCount - 1) * sheet.columnCount <= 300000,
    "工作表超过 20,000 行、60 列或 30 万个单元格。",
  );
  const data = [];
  sheet.eachRow((row) => {
    const fields = Array.from({ length: sheet.columnCount }, (_, j) => {
      const v = row.getCell(j + 1).value;
      if (v == null) return "";
      if (v instanceof Date) return v.toISOString().replace("T00:00:00.000Z", "").replace(".000Z", "");
      check(typeof v !== "object", "存在公式、链接、错误值或富文本，请粘贴为纯值后重试。");
      return String(v).trim();
    });
    if (fields.some(Boolean)) data.push(fields);
  });
  return data;
}
// Exact sums at up to six decimal places. Reject unsupported numeric formats.
function units(str) {
  if (!/^[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,6})?$/.test(str)) return null;
  const [whole, frac = ""] = str.replaceAll(",", "").replace(/^[+-]/, "").split(".");
  const n = Number(whole + frac.padEnd(6, "0"));
  return Number.isSafeInteger(n) ? (str.startsWith("-") ? -n : n) : null;
}
function setup(matrix, sample = false) {
  check(matrix.length >= 2, "请至少提供一行列名和一行数据。");
  headers = matrix[0];
  rows = matrix.slice(1);
  check(
    headers.every((x) => x && x.length <= 60) && new Set(headers).size === headers.length,
    "请填写唯一列名，每列最多 60 字。",
  );
  check(
    rows.every((r) => r.length === headers.length),
    "每行列数必须与表头一致，请检查逗号和空列。",
  );
  check(rows.length * headers.length <= 300000, "最多处理 30 万个单元格。");
  numeric = headers.map(
    (_, i) => rows.some((r) => r[i] !== "") && rows.every((r) => !r[i] || units(r[i]) !== null),
  );
  const cols = headers.map((x, i) => [i, x]),
    nums = cols.filter(([i]) => numeric[i]);
  options("dim", cols);
  options("value", nums);
  options("filter", [["", "不筛选"], ...cols]);
  $("dim").value = String(Math.max(0, numeric.indexOf(false)));
  $("agg").value = nums.length ? "sum" : "count";
  $("limit").value = "0";
  for (const o of $("agg").options) o.disabled = !nums.length && o.value !== "count";
  if (nums.length)
    $("value").value = String(
      (nums.find(([, n]) => /销售额|金额|营收|数量|销量|收入/.test(n)) || nums[0])[0],
    );
  if (sample) {
    $("dim").value = "1";
    $("value").value = "4";
    $("filter").value = "0";
  }
  choices();
  if (sample) $("choice").value = "2011-11";
  set("fileInfo", filename + " · " + rows.length.toLocaleString() + " 行 × " + headers.length + " 列");
  set(
    "schema",
    "可计算数值列　" +
      (nums.map((x) => x[1]).join("、") || "未识别，仅可计数") +
      "。空值不参与求和及平均，行数包含空值。",
  );
  $("work").hidden = false;
  $("empty").hidden = true;
  const eg =
    "按" +
    headers[+value("dim")] +
    "看" +
    (nums.length ? headers[+value("value")] + "合计" : "行数") +
    "前5名";
  $("prompt").placeholder = eg;
  set("hint", "可问“" + eg + "”，请使用完整列名。问数沿用上方筛选，调整选项后会自动重算。");
  if (
    ["商品", "地区", "销售额"].every((x) => headers.includes(x)) &&
    numeric[headers.indexOf("销售额")]
  ) {
    set(
      "hint",
      "也可以问“帮我找出销售额最高的五个商品，分析各个地区的销售差异，并生成 Excel 报告”。地区对比覆盖筛选后的全部商品。",
    );
  }
  calculate();
}
function choices() {
  const k = value("filter");
  const vals = k === "" ? [] : [...new Set(rows.map((r) => r[+k]))].sort();
  options(
    "choice",
    vals.map((v) => [v, v || "（空白）"]),
  );
  $("choice").disabled = k === "";
}
function calculate() {
  $("secondary").hidden = true;
  try {
    $("message").hidden = true;
    const d = +value("dim"),
      m = +value("value"),
      agg = value("agg"),
      f = value("filter"),
      choice = value("choice"),
      cap = +value("limit");
    $("value").disabled = agg === "count" || !numeric.some(Boolean);
    const groups = new Map();
    let count = 0,
      total = 0,
      filled = 0;
    for (const row of rows) {
      if (f !== "" && row[+f] !== choice) continue;
      const name = row[d];
      if (!groups.has(name)) groups.set(name, { name, n: 0, sum: 0, used: 0 });
      const g = groups.get(name);
      g.n++;
      count++;
      if (agg === "count" || !row[m]) continue;
      const a = units(row[m]);
      g.sum += a;
      total += a;
      filled++;
      g.used++;
      check(
        Number.isSafeInteger(g.sum) && Number.isSafeInteger(total),
        "合计超出精确计算范围，请缩小筛选范围。",
      );
    }
    check(count, "无匹配行。");
    const stat = (s, n, all) => (agg === "count" ? all : !n ? null : s / 1e6 / (agg === "avg" ? n : 1));
    const all = [...groups.values()].map((g) => [g.name, g.n, stat(g.sum, g.used, g.n)]);
    all.sort((a, b) => (b[2] ?? -Infinity) - (a[2] ?? -Infinity));
    const view = all.slice(0, cap || all.length);
    const available = all.filter((r) => r[2] !== null);
    const gap = available.length > 1 ? available[0][2] - available.at(-1)[2] : null;
    const metric = agg === "count" ? "行数" : headers[m] + (agg === "avg" ? "均值" : "合计");
    const cond = f === "" ? "全部行" : headers[+f] + " = " + (choice || "（空白）");
    const title = headers[d] + " · " + metric + "　" + cond;
    const format = (n) => (n === null ? "—" : money.format(n));
    set("caption", title);
    set("label", headers[d]);
    set("measure", metric);
    const grand = stat(total, filled, count);
    set(
      "stats",
      "筛选后 " +
        count +
        " 行，" +
        all.length +
        " 组" +
        (agg === "count" ? "" : "，有效数值 " + filled + " 行") +
        "。全量" +
        metric +
        " " +
        format(grand) +
        "。图表最多展示 10 组，明细预览 " +
        Math.min(view.length, 200) +
        " 组，导出 " +
        view.length +
        " 组。",
    );
    const comparison =
      gap === null
        ? ""
        : (available[0][0] || "（空白）") +
          " 与 " +
          (available.at(-1)[0] || "（空白）") +
          " 分列首尾，相差 " +
          format(gap) +
          "。";
    if (comparison) $("stats").append(" " + comparison);
    $("values").replaceChildren(
      ...view.slice(0, 200).map(([k, n, a]) => {
        const tr = document.createElement("tr");
        for (const x of [k || "（空白）", n, format(a)]) {
          const td = document.createElement("td");
          td.textContent = x;
          tr.append(td);
        }
        return tr;
      }),
    );
    $("results").hidden = false;
    chart = chart || echarts.init($("graph"));
    chart.resize();
    const top = view.slice(0, 10);
    chart.setOption(
      {
        animation: false,
        grid: { left: 4, right: 16, top: 12, bottom: 8, containLabel: true },
        tooltip: { trigger: "axis", renderMode: "richText" },
        xAxis: { type: "value", splitNumber: 3, axisLabel: { hideOverlap: true } },
        yAxis: {
          type: "category",
          inverse: true,
          data: top.map((x) => x[0] || "（空白）"),
          axisLabel: { width: 96, overflow: "truncate" },
        },
        series: [
          {
            type: "bar",
            barMaxWidth: 21,
            data: top.map((x) => x[2]),
            itemStyle: { color: (x) => (x.value < 0 ? "#be583d" : "#088674"), borderRadius: 4 },
          },
        ],
      },
      true,
    );
    output = { view, title, comparison, header: [headers[d], "源行数", metric], grand, count };
  } catch (e) {
    problem(e);
  }
}
function parseQuestion(q) {
  const num = { 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10 };
  const cols = headers
    .map((h, i) => [h.replace(/\s+/g, ""), i])
    .sort((a, b) => b[0].length - a[0].length);
  check(
    cols.every(([h]) => h) && new Set(cols.map((x) => x[0])).size === cols.length,
    "列名去空格后有冲突，请用选项分析。",
  );
  let s = q.replace(/\s+/g, "");
  // Accept metric-first questions too. Any unknown condition fails closed.
  s = s.replace(/^(?:请)?(?:帮我)?(?:找出|列出|查看)?/, "");
  for (const [h, i] of cols) {
    if (!numeric[i] || !s.startsWith(h)) continue;
    const request = s
      .slice(h.length)
      .match(/^最高的?(\d+|[一二两三四五六七八九十])(?:个|款|种|组)?(.+)$/);
    if (!request) continue;
    const d = cols.find(([c]) => c === request[2]);
    check(d, "未识别分组列，请使用完整列名。");
    const limit = num[request[1]] || Number(request[1]);
    check(limit > 0 && limit <= 20000, "排名数量应为 1 至 20000。");
    return [d[1], "sum", i, limit];
  }
  const rank = s.match(/(?:前|top)(\d+|[一二两三四五六七八九十])(?:名|个|组)?$/i);
  const cap = rank ? num[rank[1]] || Number(rank[1]) : 0;
  check(!rank || (cap > 0 && cap <= 20000), "请指定 1 至 20000 之间的排名数量。");
  if (rank) s = s.slice(0, -rank[0].length);
  s = s.replace(/^(?:请)?(?:按照|按)/, "");
  const dim = cols.find(([h]) => s.startsWith(h));
  check(dim, "请从分组列名开始，例如“按地区看销售额合计”。");
  s = s.slice(dim[0].length).replace(/^(?:统计|查看|看|的)/, "");
  if (/^(?:行数|计数|记录数)$/.test(s)) return [dim[1], "count", null, cap];
  const col = cols.find(([h, i]) => numeric[i] && s.startsWith(h));
  check(col, "未匹配数值列，请使用完整列名。");
  const suffix = s.slice(col[0].length);
  check(
    /^(?:合计|总和|求和|平均值?|均值|最高的?)?$/.test(suffix),
    "暂不支持此条件，请通过上方选项筛选后重试。",
  );
  return [dim[1], /^平|^均/.test(suffix) ? "avg" : "sum", col[1], cap];
}
$("ask").onsubmit = (e) => {
  e.preventDefault();
  try {
    let text = value("prompt")
      .replace(/\s+/g, "")
      .replace(/[。？?！!]$/, "");
    const exportNow = /[，,]?(?:并)?(?:生成|导出)(?:excel|xlsx)(?:报告|报表)?$/i.test(text);
    if (exportNow) text = text.replace(/[，,]?(?:并)?(?:生成|导出)(?:excel|xlsx)(?:报告|报表)?$/i, "");
    const comparison = text.match(/[，,](?:分析|比较|对比)(?:各个|不同|各)?(.+?)的(.+?)差异$/);
    if (comparison) text = text.slice(0, -comparison[0].length);
    const [d, a, m, n] = parseQuestion(text);
    let second = -1;
    if (comparison) {
      second = headers.findIndex((h) => h.replace(/\s+/g, "") === comparison[1]);
      check(
        second !== -1 &&
          m !== null &&
          a === "sum" &&
          [headers[m].replace(/\s+/g, ""), headers[m] === "销售额" ? "销售" : null].includes(
            comparison[2],
          ),
        "请指定已有的分组列和同一个求和指标。",
      );
    }
    $("dim").value = d;
    $("agg").value = a;
    if (m !== null) $("value").value = m;
    if (![...$("limit").options].some((o) => +o.value === n)) $("limit").add(new Option("前 " + n, n));
    $("limit").value = n;
    if (second !== -1) {
      $("dim").value = second;
      $("limit").value = "0";
      calculate();
      const secondary = output;
      $("dim").value = d;
      $("limit").value = n;
      if (!secondary) return;
      const lines = [...$("values").children].map((tr) => tr.cloneNode(true));
      calculate();
      if (!output) return;
      output.secondary = secondary;
      set("secondTitle", secondary.title);
      set(
        "secondInfo",
        "按筛选后的全部行对比，共 " +
          secondary.view.length +
          " 组。" +
          secondary.comparison +
          " 预览前 200 组，导出包含全部分组。",
      );
      set("compareLabel", headers[second]);
      set("compareMetric", secondary.header[2]);
      $("compareRows").replaceChildren(...lines);
      $("secondary").hidden = false;
    } else calculate();
    if (output && exportNow) $("download").click();
  } catch (e) {
    problem(e);
  }
};
$("download").onclick = async () => {
  try {
    const book = new ExcelJS.Workbook(),
      s = book.addWorksheet("分组结果");
    s.addRows([output.header, ...output.view]);
    s.columns.forEach((c) => (c.width = 28));
    s.getRow(1).font = { bold: true };
    const info = book.addWorksheet("统计口径");
    info.addRows([
      ["来源", filename],
      ["工作表", workbook ? $("sheet").selectedOptions[0].text : "CSV"],
      ["条件", output.title],
      ["源行数", output.count],
      ["全部匹配行的统计值", output.grand],
      ["导出组数", output.view.length],
    ]);
    if (output.secondary) {
      const extra = output.secondary,
        detail = book.addWorksheet("分组对比");
      detail.addRows([extra.header, ...extra.view]);
      detail.columns.forEach((c) => (c.width = 28));
      detail.getRow(1).font = { bold: true };
      info.addRows([
        ["对比范围", extra.title],
        ["对比结果", extra.comparison],
      ]);
    }
    if (output.comparison) info.addRow(["全组差异", output.comparison]);
    if (source)
      info.addRow([
        "改编自",
        "Daqing Chen (2015), UCI, https://doi.org/10.24432/C5BW33, CC BY 4.0, https://creativecommons.org/licenses/by/4.0/",
      ]);
    info.columns.forEach((c) => (c.width = 45));
    const a = document.createElement("a");
    a.download = "analysis.xlsx";
    a.href = URL.createObjectURL(new Blob([await book.xlsx.writeBuffer()]));
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  } catch {
    problem(Error("导出失败，请重新选择列后重试。"));
  }
};
function loadSheet() {
  $("prompt").value = "";
  $("work").hidden = false;
  $("empty").hidden = true;
  try {
    setup(sheetData(workbook.worksheets[+value("sheet")]));
  } catch (e) {
    rows = null;
    set("hint", "");
    set("fileInfo", filename);
    set("schema", "请切换工作表或换一份文件。");
    problem(e);
  }
  for (const el of document.querySelectorAll(".fields select,#ask input,#ask button"))
    if (!rows) el.disabled = true;
    else if (!["value", "choice"].includes(el.id)) el.disabled = false;
}
async function load(file) {
  reset();
  const token = epoch;
  source = !file;
  $("sheet").hidden = true;
  try {
    check(!file || file.size <= 5242880, "文件大于 5 MB。");
    const bytes = await (file
      ? file.arrayBuffer()
      : fetch("retail.csv").then((r) => {
          check(r.ok, "样例加载失败，请重试。");
          return r.arrayBuffer();
        }));
    if (epoch !== token) return;
    filename = file ? file.name : "UCI Online Retail · GBP";
    if (file && /\.xlsx$/i.test(file.name)) {
      const book = await new ExcelJS.Workbook().xlsx.load(bytes);
      if (epoch !== token) return;
      check(book.worksheets.length, "没有工作表。");
      workbook = book;
      options(
        "sheet",
        book.worksheets.map((s, i) => [i, s.name]),
      );
      $("sheet").hidden = false;
      loadSheet();
    } else {
      check(!file || /\.csv$/i.test(file.name), "请选择 .xlsx 或 .csv 文件。");
      setup(readCsv(bytes), !file);
    }
  } catch (e) {
    if (epoch === token) problem(e);
  }
}
$("clear").onclick = reset;
$("choose").onclick = () => $("file").click();
$("file").onchange = (e) => {
  const f = e.target.files[0];
  if (f) load(f);
};
$("sample").onclick = () => load(null);
$("sheet").onchange = loadSheet;
for (const id of ["dim", "agg", "value", "filter", "choice", "limit"])
  $(id).onchange = () => {
    if (id === "filter") choices();
    $("prompt").value = "";
    calculate();
  };
window.addEventListener("resize", () => chart?.resize());

$("sample").disabled = $("choose").disabled = false;

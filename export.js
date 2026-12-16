"use strict";

async function loadExcel() {
  if (window.ExcelJS) return;
  await new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "static/vendor/exceljs.min.js";
    script.onload = resolve;
    script.onerror = () => reject(new Error("报表组件加载失败，请稍后重试。"));
    document.head.append(script);
  });
}

window.exportDemo = async function (data, config) {
  await loadExcel();
  const book = new ExcelJS.Workbook();
  const {plan, current, prior, rows, series, focus} = data;
  const {metric, month, group} = plan;
  const unit = metric === "orders" ? "单" : "元";
  const label = config.metrics[metric] + "（" + unit + "）";
  const now = month + " 月", before = month - 1 + " 月";
  const number = (n, key = metric) => (n == null || key === "orders") ? n : n / 100;
  const format = key => key === "orders" ? "#,##0" : "#,##0.00";
  const percent = "+0.0%;[Red]-0.0%;0.0%";
  const scope = Object.keys(config.lists).map(k => plan[k]).filter(Boolean).join("、") || "全店";

  function sheet(name, title, caption, widths, headings) {
    const tab = book.addWorksheet(name, {views:[{state:"frozen", xSplit:1, ySplit:3, showGridLines:false}]});
    tab.columns = widths.map(width => ({width}));
    const heading = tab.addRow([title]);
    const sub = tab.addRow([caption]);
    for (const row of [heading, sub]) tab.mergeCells(row.number, 1, row.number, widths.length);
    for (const [row, color, bg, height, size] of [
      [heading,"FFFFFFFF","FF15344A",34,14],
      [sub,"FF183856","FFE7F6F2",56,10],
      [tab.addRow(headings),"FFFFFFFF","FF087F71",26,11]
    ]) {
      row.height = height;
      row.eachCell(cell => {
        cell.fill = {type:"pattern",pattern:"solid",fgColor:{argb:bg}};
        cell.font = {name:"Microsoft YaHei",size,bold:row !== sub,color:{argb:color}};
        cell.alignment = {vertical:"middle",wrapText:true,indent:1};
      });
    }
    return tab;
  }
  function add(tab, values, formats = [], height = 24) {
    const row = tab.addRow(values);
    row.height = height;
    row.eachCell((cell, col) => {
      cell.font = {name:"Microsoft YaHei",size:10,color:{argb:"FF183856"}};
      if (row.number % 2 === 0) cell.fill = {type:"pattern",pattern:"solid",fgColor:{argb:"FFF2F6F9"}};
      cell.alignment = {vertical:"middle",indent:1,wrapText:true};
      if (formats[col-1]) cell.numFmt = formats[col-1];
    });
  }
  const overview = sheet("经营概览","LedgerLens   /   2026 年 " + now + "经营分析 · 合成数据",
    scope + "    " + data.summary,[24,22,22,22,19],["核心指标",now,before,"变化量","环比"]);
  for (const [key, title] of Object.entries(config.metrics)) {
    const a = current[key], b = prior[key];
    const diff = a == null || b == null ? null : a-b;
    const f = format(key);
    add(overview, [title + (key === "orders" ? "（单）" : "（元）"),number(a,key),number(b,key),
      number(diff,key),b > 0 && diff != null ? diff/b : null], [null,f,f,f,percent]);
  }
  const f = format(metric);
  const detail = sheet("分组明细",scope + "  /  " + label + "  ·  " + config.sorts[plan.sort],
    config.definitions[metric],[21,21,21,21,17,16],[config.groups[group],now,before,"变化量","环比","本次选中"]);
  for (const r of rows) add(detail,[r.name,number(r.value),number(r.before),number(r.delta),r.rate,
    focus.includes(r.name) ? "是" : "否"],[null,f,f,f,percent]);
  detail.autoFilter = "A3:F" + detail.rowCount;
  const trend = sheet("逐日趋势",label + "逐日对比","按日序对照。空白表示无对应日期或分母为零。",
    [24,30,30],["月内日期",now,before]);
  for (let d = 0; d < Math.max(...series.map(period => period.length)); ++d) {
    add(trend,[d+1+" 日",number(series[0][d]),number(series[1][d])],[null,f,f]);
  }
  const source = sheet("查询依据","统计口径与查询依据","演示使用 2026 年模拟订单，金额从分换算为元。",
    [24,110],["项目","说明"]);
  for (const [key, title] of Object.entries(config.metrics)) add(source,[title,config.definitions[key]]);
  add(source,["绑定参数",data.params.join("，")]);
  add(source,["只读 SQL",data.sql],[],335);
  return new Blob([await book.xlsx.writeBuffer()], {
    type:"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
  });
};

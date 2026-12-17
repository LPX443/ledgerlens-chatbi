"use strict";
const $ = (id) => document.getElementById(id);
const groups = {
  holdout: ["留出集 · 首测", "下方可展开对比每题的模型提案、最终计划和拒答原因。"],
  regression: [
    "回归集",
    "复查时发现的 12 题。修复前在线版与本机辅助模式均为 8/12，包含未知城市、未知商品、切换分组和撤销条件四种失败。",
  ],
  development: ["开发集", "最初用来调试的 12 道题，包含四种需要语义映射的问法。"],
};
const node = (tag, t) => {
  const n = document.createElement(tag);
  n.textContent = t;
  return n;
};
async function start() {
  const { sets } = await (await fetch("eval.json")).json();
  let key = "holdout";
  function show() {
    for (const b of $("scores").children) b.setAttribute("aria-pressed", b.value === key);
    const { rules, assisted } = sets[key];
    $("label").textContent = groups[key][0] + " · 逐题对照";
    $("explain").textContent = groups[key][1];
    $("recheck").hidden = key !== "holdout";
    if (key === "holdout") {
      const a = node("a", "查看修复后复测 ↗");
      a.href = "recheck.json";
      $("recheck").replaceChildren(
        "首次测试时，14 道有效题通过 13 道，6 道应拒题全部通过。修复后两种模式在同一批题上均为 20/20，属于回归结果。 ",
        a,
      );
    }
    const cases = assisted.cases;
    const good = cases.filter((r) => r.expected);
    const refusals = cases.filter((r) => !r.expected);
    $("counts").textContent =
      "辅助模式　有效题 " +
      good.filter((r) => !r.diff.length).length +
      "/" +
      good.length +
      (refusals.length
        ? "　应拒题 " + refusals.filter((r) => !r.diff.length).length + "/" + refusals.length
        : "") +
      "　有模型提案 " +
      cases.filter((r) => r.proposal).length +
      " 题";
    $("items").replaceChildren();
    const display = (x) => (x ? JSON.stringify(x) : "拒答");
    cases.forEach((a, i) => {
      const r = rules.cases[i];
      if ($("wrong").checked && !a.diff.length && !r.diff.length) return;
      const d = node("details", ""),
        s = node("summary", "");
      s.append(node("span", String(i + 1).padStart(2, "0") + "　" + a.question));
      for (const [label, c] of [
        ["规则", r],
        ["辅助", a],
      ]) {
        const b = node("span", label + " " + (c.diff.length ? "未通过" : "通过"));
        if (c.diff.length) b.className = "fail";
        s.append(b);
      }
      const lines = [
        a.previous ? "上轮条件  " + display(a.previous) : "",
        "预期  " + display(a.expected),
        "规则  " + display(r.actual),
        r.error,
        a.proposal ? "模型提案  " + display(a.proposal) : "无模型提案",
        "辅助  " + display(a.actual),
        a.note,
        a.error,
      ];
      d.append(s, node("pre", lines.filter(Boolean).join("\n")));
      $("items").append(d);
    });
    if (!$("items").childElementCount) $("items").textContent = "该题集两种模式均通过。";
  }
  for (const [id, [label]] of Object.entries(groups)) {
    const b = node("button", "");
    b.value = id;
    b.append(node("b", label));
    for (const [name, tag] of [
      ["规则", "rules"],
      ["模型辅助", "assisted"],
    ]) {
      const g = sets[id][tag],
        s = node("span", name + "　");
      s.append(node("strong", g.matches + " / " + g.total));
      b.append(s);
    }
    b.onclick = () => {
      key = id;
      show();
    };
    $("scores").append(b);
  }
  $("wrong").onchange = show;
  show();
}
start().catch(() => {
  $("label").textContent = "评测数据加载失败，请刷新重试。";
});

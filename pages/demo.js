"use strict";

// Browser-only adapter for the same workbench. Only the bundled fixture is opened.
window.ledgerDemo = (() => {
  let db;
  let config;
  const keys = ["sales", "orders", "profit", "refund"];
  const has = (pattern, text) => new RegExp(pattern, "i").test(text);
  const matchKeys = (patterns, text) => Object.keys(patterns).filter((k) => has(patterns[k], text));

  async function initialize() {
    async function asset(path) {
      const response = await fetch(path);
      if (!response.ok) throw new Error("演示数据暂时无法加载，请刷新页面。");
      return response;
    }
    try {
      const [library, bytes, metadata] = await Promise.all([
        initSqlJs({ locateFile: (file) => "static/vendor/" + file }),
        asset("orders.sqlite").then((r) => r.arrayBuffer()),
        asset("meta.json").then((r) => r.json()),
      ]);
      db = new library.Database(new Uint8Array(bytes));
      db.run("PRAGMA query_only=ON");
      config = metadata;
      return config;
    } finally {
      document.getElementById("loading").hidden = true;
    }
  }

  function parse(question, previous) {
    const rules = config.rules;
    const ctx = /重置|新问题|重新分析/.test(question) ? null : previous;
    const plan = { ...(ctx || config.base) };
    const fields = {};
    let s = question.replace(/\s+/g, "").replaceAll("上个月", "上月");
    if (!s || question.length > 200) throw new Error(rules.unclear);
    for (const [key, pattern] of Object.entries(rules.guards.clear)) {
      const rx = new RegExp(pattern, "g");
      for (const hit of s.match(rx) || []) {
        if (!ctx?.[key] || config.lists[key].some((v) => hit.includes(v) && ctx[key] !== v))
          throw new Error("取消的条件与上轮不符，请检查筛选。");
        fields[key] = "";
      }
      s = s.replace(rx, "");
    }
    if (has(rules.block, question)) throw new Error("请输入要查询的经营指标。");
    if (
      has(rules.out, s) ||
      /全国|上上月|排除|不含|不要|去掉|不看|除了|(?:\d+|几)个月|[年月]\d+[号日]|20\d\d[./-]/.test(s) ||
      Array.from(s.matchAll(/(\d{4})年/g)).some((m) => m[1] !== "2026")
    ) {
      throw new Error(rules.help);
    }
    s = s
      .replace(/十一月/g, "11月")
      .replace(/十二月/g, "12月")
      .replace(/([一二两三四五六七八九十])月/g, (_, n) => rules.numbers[n] + "月");
    const months = s.match(/\d+月|(?<!比)上月|本月|这个?月/g) || [];
    if (months.length > 1 || /[\d一二三四五六七八九十][至到~\-－]\d+月/.test(s))
      throw new Error(rules.help);
    if (months.length) {
      const token = months[0];
      fields.month = token === "上月" ? (ctx?.month || 11) - 1 : parseInt(token) || 11;
      if (!config.months.includes(fields.month)) throw new Error(rules.help);
    }
    if (s.replace(new RegExp(rules.guards.known, "gi"), "")) throw new Error(rules.guards.hint);
    for (const [key, values] of Object.entries(config.lists)) {
      const matches = values.filter((v) => s.includes(v));
      if (matches.length > 1) throw new Error("每个维度只选一个筛选值，或用分组比较。");
      if (matches.length) fields[key] = matches[0];
      else if (
        has("清空筛选|取消筛选|不筛选|全店|(?:各|每个|所有|不同|不限|全部)" + config.groups[key], s)
      )
        fields[key] = "";
    }
    const metrics = matchKeys(rules.metric, s);
    if (metrics.length > 1) throw new Error("每次请选择一个指标，可在概览里切换。");
    if (metrics.length) fields.metric = metrics[0];
    const groups = matchKeys(rules.group, s);
    if (groups.length) {
      const explicit = groups.find((k) =>
        has("(?:按|各|每个|分|哪个|不同|所有)(?:" + rules.group[k] + ")", s),
      );
      if (explicit) fields[explicit] ??= "";
      fields.group = explicit || groups[0];
    }
    const rank = s.match(
      /(?:前|TOP)(\d+|[一二两三四五六七八九十])|(\d+|[一二两三四五六七八九十])(?:款|个商品|种商品|个产品|名|个品类|个渠道|个城市)/i,
    );
    if (rank) {
      const n = rank[1] || rank[2];
      fields.limit = rules.numbers[n] || Number(n);
      if (fields.limit < 1 || fields.limit > 10) throw new Error("排名数量支持 1 至 10。");
    } else if (/哪款|哪个|第一名/.test(s)) fields.limit = 1;
    else if (fields.metric || fields.group || /全部|所有|不限制|各|按|分组/.test(s)) fields.limit = 0;

    if (has(rules.fall, s)) fields.sort = "fall";
    else if (has(rules.rise, s)) fields.sort = "rise";
    else if (/环比.*(?:少|多|差|高|低)/.test(s)) throw new Error("请明确按增加额还是减少额排名。");
    else if (fields.metric || fields.group || /最高|最多|最大|排行|各|按|前|top/i.test(s))
      fields.sort = "value";
    if (!Object.keys(fields).length || (!ctx && !fields.metric && !fields.group && !fields.sort)) {
      throw new Error(rules.unclear);
    }
    const inherited = Object.keys(plan).filter(
      (k) => ctx && !(k in fields) && plan[k] !== config.base[k],
    );
    return { plan: { ...plan, ...fields }, trace: { explicit: fields, inherited, model: null } };
  }

  function query(plan) {
    const started = performance.now();
    const { month, group, metric, sort, limit } = plan;
    if (
      !Object.hasOwn(config.columns, group) ||
      !Object.hasOwn(config.metrics, metric) ||
      !Object.hasOwn(config.sorts, sort) ||
      !config.months.includes(month) ||
      !Number.isInteger(limit) ||
      limit < 0 ||
      limit > 10
    )
      throw new Error(config.rules.help);
    const dimension = config.columns[group];
    const date = (m) => "2026-" + String(m).padStart(2, "0") + "-01";
    const params = [date(month - 1), date(month + 1)];
    const where = ["o.status = 'paid'", "o.sale_date >= ?", "o.sale_date < ?"];
    for (const [key, column] of Object.entries(config.columns)) {
      if (plan[key]) {
        if (!config.lists[key].includes(plan[key])) throw new Error("请核对筛选值。");
        where.push(column + " = ?");
        params.push(plan[key]);
      }
    }
    const sql = [
      "SELECT o.sale_date, " + dimension + " AS segment,",
      "       " + config.select,
      config.join,
      "WHERE " + where.join("\n  AND "),
      "GROUP BY o.sale_date, " + dimension,
      "ORDER BY o.sale_date, " + dimension,
      "LIMIT 700",
    ].join("\n");
    const records = db.exec(sql, params)[0]?.values || [];
    if (!records.length) throw new Error("这组筛选条件没有匹配订单，请尝试清空筛选。");
    if (records.length >= 700) throw new Error("结果过多，请缩小范围。");

    const empty = () => ({ sales: 0, orders: 0, profit: 0, refund: 0 });
    const monthly = [empty(), empty()];
    const days = monthly.map((_, i) =>
      Array.from({ length: new Date(2026, month - i, 0).getDate() }, empty),
    );
    const segments = new Map();
    for (const [day, name, ...amounts] of records) {
      const index = month - Number(day.slice(5, 7));
      if (!segments.has(name)) segments.set(name, [empty(), empty()]);
      const daily = days[index][Number(day.slice(-2)) - 1];
      for (const bucket of [monthly[index], daily, segments.get(name)[index]]) {
        keys.forEach((key, i) => {
          bucket[key] += amounts[i];
        });
      }
    }
    function finish(bucket) {
      const aov = bucket.orders ? Math.round(bucket.sales / bucket.orders) : null;
      return { ...bucket, aov };
    }
    const [current, prior] = monthly.map(finish);
    const series = days.map((period) => period.map((d) => finish(d)[metric]));
    const rows = Array.from(segments, ([name, pair]) => {
      const [value, before] = pair.map((b) => finish(b)[metric]);
      const delta = value == null || before == null ? null : value - before;
      return { name, value, before, delta, rate: before > 0 && delta != null ? delta / before : null };
    });
    const order = sort === "value" ? "value" : "delta";
    const sign = sort === "fall" ? 1 : -1;
    rows.sort(
      (a, b) =>
        Number(a[order] == null) - Number(b[order] == null) ||
        sign * (a[order] - b[order]) ||
        (a.name < b.name ? -1 : 1),
    );
    const selected = rows
      .filter((r) => sort === "value" || r.delta * sign < 0)
      .slice(0, limit || rows.length);
    const result = {
      current,
      prior,
      series,
      rows,
      focus: selected.map((r) => r.name),
      plan,
      sql,
      params,
      engine: config.db,
      count: records.length,
      elapsed: Math.round(performance.now() - started),
    };
    result.summary = explain(result, selected);
    return result;
  }

  function explain({ plan, current, prior, rows }, selected) {
    const { metric, sort, group, month } = plan;
    const format = (n) => {
      if (n == null) return "无基数";
      return metric === "orders" ? amount(n, metric) + " 单" : "¥" + amount(n, metric);
    };
    const a = current[metric],
      b = prior[metric];
    const change = a - b;
    let text = month + " 月" + config.metrics[metric] + " " + format(a) + "，";
    if (b <= 0 || a == null) text += "缺少可比基数。";
    else if (!change) text += "与上月持平。";
    else
      text +=
        "环比" +
        (change > 0 ? "增加 " : "减少 ") +
        format(Math.abs(change)) +
        "（" +
        ((100 * Math.abs(change)) / b).toFixed(1) +
        "%）。";
    if (!selected.length) return text + "没有符合所选变化方向的分组。";
    if (rows.length === 1) return text;
    const first = selected[0];
    if (sort === "value")
      return (
        text + first.name + "排名第一，" + config.metrics[metric] + "为 " + format(first.value) + "。"
      );
    const direction = sort === "fall" ? "减少" : "增加";
    if (metric === "aov")
      return (
        text +
        first.name +
        "的客单价" +
        direction +
        "最多，较上月" +
        direction +
        " " +
        format(Math.abs(first.delta)) +
        "。"
      );
    const subtotal = selected.reduce((sum, r) => sum + r.delta, 0);
    const other = change - subtotal;
    text +=
      selected.length <= 3
        ? selected.map((r) => r.name).join("、")
        : "选中的 " + selected.length + " 个分组";
    text += (selected.length > 1 ? "合计" : "") + direction + " " + format(Math.abs(subtotal));
    if (selected.length === rows.length) return text + "。";
    if (!other) return text + "，其余分组合计持平。";
    return (
      text +
      "，其余" +
      config.groups[group] +
      (other > 0 ? "净增 " : "净减 ") +
      format(Math.abs(other)) +
      "。"
    );
  }

  return async (path, body) => {
    if (path === "meta") return initialize();
    if (path === "query") {
      const { plan, trace } = parse(body.question, body.previous);
      return { ...query(plan), trace };
    }
    if (path === "export") return window.exportDemo(query(body), config);
    if (path === "plan") return query(body);
    throw new Error("请选择查询功能。");
  };
})();

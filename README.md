# LedgerLens 2.0 · 企业智能数据分析助手（ChatBI）

[在线演示](https://lpx443.github.io/ledgerlens-chatbi/)　·　[表格分析](https://lpx443.github.io/ledgerlens-chatbi/static/import.html)　·　[逐题评测](https://lpx443.github.io/ledgerlens-chatbi/static/evaluation.html)　·　[本机运行](#本机运行)

用中文提问，查看月度经营变化、对应的查询语句和可下载的 Excel 明细。演示库使用确定性生成的模拟订单。默认使用 SQLite，支持本地 Qwen3 4B 和纯规则两种解析方式。

在线演示用浏览器规则解析中文问题，使用 sql.js 执行 SQLite 查询，支持连续追问、筛选、数据图表和 Excel 导出。可以先问「11 月销售额下降最多的三款商品」，再追问「只看福州」。本地完整版可切换到 Qwen3 4B 辅助解析。

![经营分析工作台](reports/workbench.png)

## 三个入口

| 入口 | 可以直接验证的操作 | 运行方式 |
| --- | --- | --- |
| [模拟订单](https://lpx443.github.io/ledgerlens-chatbi/) | 问「10 月福州电商平台销售额」，再问「把福州的筛选去掉，保留电商平台」。试问「三明市的销售额」应提示核对，旧图表会收起。 | 线上由规则解析，浏览器 SQLite 执行。本机可启用 Qwen3 4B。 |
| [表格分析](https://lpx443.github.io/ledgerlens-chatbi/static/import.html) | 点「试用公开零售数据」，在 2011 年 10 月和 11 月间切换，查看净额。也可读取自己的表格。 | 浏览器内用 ExcelJS 与 CSV 解析器读取数据，ECharts 绘图，刷新后清空。 |
| [问数评测](https://lpx443.github.io/ledgerlens-chatbi/static/evaluation.html) | 勾选「只看有失败的题」，展开查看预期计划、模型提案、执行结果和拒答原因。 | 展示本机离线评测快照，线上不运行模型。 |

```mermaid
flowchart LR
  A[模拟库问句] --> B[实体和上下文校验]
  B -->|条件不清| C[请用户核对]
  B --> D[规则或 Qwen3 提案]
  D --> E[计划校验与参数绑定]
  E --> F[只读 SQLite 或 MySQL]
  F --> G[指标计算与差额拆解]
  G --> H[图表和 Excel]
  I[用户 XLSX 或 CSV] --> J[浏览器识别列和分组聚合]
  J --> H
```

### 导入自己的表格

第一行为唯一列名。示例可用以下三列。以 UTF-8 或 GB18030 保存 CSV，也可用 XLSX 选择工作表。

```csv
地区,商品,销售额
福州,苹果,100
厦门,橙子,20
泉州,橙子,130
福州,橙子,14
```

- 输入「帮我找出销售额最高的五个商品，分析各个地区的销售差异，并生成 Excel 报告」。橙子合计 164，福州合计 114。地区比较以筛选后的全部行为准。可在下载的「统计口径」中核对范围。
- 单项示例有「按地区看销售额平均值」「按商品看行数」「按地区看销售额合计前 5 名」。请使用实际列名，按下拉框筛选。该入口支持限定句式和单表分析，不会把文件或问题发送给模型，也不会导入模拟数据库。
- 仅打开可信文件。单文件 ≤ 5 MB，选中工作表最多 2 万行数据、60 列、30 万个数据单元格。公式、富文本或链接请先粘贴为值。数值列支持最多 6 位小数，空值不参与均值，超出精确范围时请分批分析。图表展示至多 10 组，表格预览至多 200 组。导出保留选择的全部分组。

## 本机运行

Windows 双击 **start.cmd**。首次在新目录使用时需 Python 3.11–3.13 和可访问的 Python 包源。程序会建立虚拟环境、安装依赖、生成数据库，随后打开 http://127.0.0.1:8720/ 。在启动窗口按 Ctrl+C 可停止服务。默认直接使用规则模式。需要本地模型时，可按下方步骤准备权重。

在终端也可以从项目根目录运行以下命令。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m ledger --open
```

在另一台 Windows x64 电脑上启用模型时，先退出正在运行的演示，再执行以下命令。脚本下载 llama.cpp 与约 2.5 GB 的 Qwen3-4B-Instruct-2507 量化权重，核对 SHA-256。可为第一条命令加上 --mirror 从 ModelScope 获取权重。显卡初始化失败时，在第二条命令末尾加 --cpu。

```powershell
.\.venv\Scripts\python.exe -m tools.setup_model
.\.venv\Scripts\python.exe -m ledger --local --open
```

也可以在启动前设置 BI_API_BASE、BI_MODEL、BI_API_KEY 接入兼容 Chat Completions 的接口。BI_API_BASE 填写以 /v1 结尾的 HTTPS 地址或本机 127.0.0.1 服务地址。使用远程模型需要在页面主动选择，发出的内容包括问题、可用枚举和上轮查询计划。订单聚合与报表计算在本地进行。

## 演示流程

1. 输入“11 月销售额为什么下降？找出降额最大的三款商品”。查看 11 月净销售额 804,750.87 元，10 月为 1,029,417.06 元，环比减少 224,666.19 元，降幅 21.8%。
2. 指出降噪耳机、露营帐篷和机械键盘分别减少 136,086.05、92,575.42 和 51,539.87 元。三款合计减少 280,201.34 元，其他七款净增 55,535.15 元，合并后恰好等于全店变化。这是按商品做的金额分解。要解释消费者行为还需要流量、库存、活动等额外证据。
3. 追问“只看福州”，再问“改看 10 月，按渠道看订单量”。界面会保留福州，切换月份、指标和分组。点击「查看 SQL」查看模型提案、实际参数、查询计划和绑定值。可用「清空筛选」移除限定，也可从「零售模拟库」选择新问题。
4. 点击「导出 Excel」，核对经营概览、分组明细、逐日趋势和查询依据。点击「查询记录」恢复当前页面最近的查询。刷新页面会重置记录。

## 数据与计算

- 2026 年 5–11 月共 23,366 笔合成订单，其中 22,526 笔已支付。含福州、厦门、泉州，3 种渠道，3 个品类和 10 款商品。5 月作为 6 月的对照基期，可查月份为 6–11 月。每次选一个月、一个核心指标和一个分组，可同时叠加多个维度的单值筛选。
- 净销售额为支付金额减退款额。订单量统计已支付订单，含后续全额退款的订单。退款归到原订单月。商品毛利从净销售额中减去留存商品成本。客单价按总净销售额除以总订单量计算。无可比基数时环比留空。
- 金额以整数分存储。按月、按日和按组分别聚合。排名支持当月值、增加量或减少量。变化排名只选符合方向的分组，明细包含其他组。客单价按总额和总单数重算。
- 适合零售月度对比。同比、销量件数、净利润、库存和订单之外的因果问题超出样例范围。自然语言解析可能遗漏陌生说法，运行前后可通过筛选窗和查询依据核对口径。

## 代码入口

| 文件 | 职责 |
| --- | --- |
| ledger/data.py | 生成商品、网点与订单三张表，初始化 SQLite 或 MySQL |
| ledger/plan.py | 提取显式条件，结合上下文和模型提案生成 Pydantic 查询计划 |
| ledger/analytics.py | 从允许的列映射生成参数化 SELECT，限制结果行数，用 pandas 核算差额和排名 |
| ledger/api.py | 提供 /api/meta、/api/query、/api/plan、/api/export |
| ledger/workbook.py | 根据同一计划重新计算并导出四张 Excel 工作表 |
| static/ | 原生 JavaScript 工作台、ECharts 本地资源与第三方许可 |

问数接口只接收问题、上一轮计划和模型开关。模型只输出 JSON。程序优先采用用户明确写出的月份、维度、筛选值和名次数。参数校验后编译 SQL，SQLite 连接以只读方式打开。模型超时或返回异常时回退至本地规则，无法确定需求时提示补充条件。

## 复现实验

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tools.evaluate
.\.venv\Scripts\python.exe -m tools.evaluate --local --port 18849
```

最后一条命令会启动临时模型进程。在模型已经运行且端口为 18834 时，可先设置环境变量 BI_MODEL_PORT 为 18834，再运行第二条命令以复用该进程。纯规则结果保存在 reports/rules.json，双模式结果见 [逐题对照](reports/comparison.json)。

验收覆盖 15 项 Python 测试。12 道开发题逐项比较月份、指标、分组、方向、数量与四个筛选值，所有字段均相同才计为命中。纯规则命中 8 道，Qwen3 4B 加规则校验命中 12 道。例如“顾客一笔交易平均花多少钱”需要映射到客单价。题集参与了调试，只能反映这个版本在该题集上的表现。

### 首测与复测

| 题集 | 规则 | Qwen3 4B 辅助 | 用途 |
| --- | ---: | ---: | --- |
| 开发集 | 8/12 | 12/12 | 检查口语表达，开发时已看题 |
| 问题回归集 | 12/12 | 12/12 | 旧版两种模式均为 8/12，修复未知实体和两类上下文冲突 |
| 留出集首次测试 | 19/20 | 19/20 | 14 题应执行，13 题完全匹配。6 题应拒绝，均正确拒绝 |
| 原留出集修复后复测 | 20/20 | 20/20 | 已查看失败样例，属于回归结果 |

[题集冻结版本](https://github.com/LPX443/ledgerlens-chatbi/tree/26f6ebd/benchmarks) · [首次记录](static/eval.json) · [复测记录](static/recheck.json) · [评分脚本](tools/benchmark.py)

“八月份各地区的净销售额”首次被误拒绝。词组匹配时先消耗了“各地”，剩余的“区”触发未知条件检查。修复后同时支持“各地”和“各地区”。所有题目均为自建小样本，评测规则比较完整查询计划或预期拒答，不评价开放域问答。辅助模式会在模型调用前拦截超范围问题，故通过题数不能当成模型独立作答的正确数。

在本机模型服务运行时，另开 PowerShell 执行下列命令。不设置端口时可单独测试规则。

```powershell
$env:BI_MODEL_PORT="18834"
.\.venv\Scripts\python.exe -m tools.benchmark --out reports/benchmark.json
```

### 公开零售数据实验

[UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online%2Bretail) 由 Daqing Chen 于 2015 年发布，[DOI](https://doi.org/10.24432/C5BW33)，采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本仓库按同许可提供清洗、汇总后的 [314 行 CSV](static/retail.csv) 和[对账记录](static/retail.json)。仅保留开票月、国家或地区、三类金额和行数，未发布客户标识或原始明细。

下载 UCI 压缩包后运行 `python -m tools.retail_experiment "online+retail.zip"`。脚本读取 541,909 行交易明细，剔除非正单价等无效记录 2,517 行。530,104 行为正向交易，9,288 行为冲减。负数量或编号以 C 开头的单据按开票月冲减。单价乘以数量绝对值后逐行四舍五入到便士。Python 直接累计与 SQLite 分组后再汇总的 13 个月净额逐一相等。

选择两个完整月份比较。2011 年 10 月净额 £1,070,704.67，11 月 £1,461,756.25，净增 £391,051.58。英国增加 £405,367.59，其余市场合计减少 £14,316.01。以上是按市场对金额变化做的分解，不能判定促销或用户行为的因果影响。12 月数据不完整。

![公开数据分组与筛选](reports/retail.png)

## 构建 GitHub Pages 演示

在安装了 Python 项目依赖与 Node.js 的环境中，从仓库根目录执行以下命令。构建脚本用固定种子创建独立的订单数据库，复制本地前端与必要的浏览器库。输出目录需为空。部署时将生成目录的内容发布到 gh-pages 分支根目录。

```shell
npm install --no-save --ignore-scripts sql.js@1.13.0 exceljs@4.4.0
python -m tools.build_pages site
python -m http.server 8080 --bind 127.0.0.1 --directory site
```

访问 http://127.0.0.1:8080/ 预览。浏览器端的查询与导出逻辑见 [pages/demo.js](pages/demo.js) 和 [pages/export.js](pages/export.js)。构建产物的 static/vendor 目录附带第三方许可。

保持上面的站点运行，另开终端执行浏览器回归检查。默认使用 Chrome，安装 Edge 的 Windows 环境可设置 BROWSER_CHANNEL 为 msedge。

```powershell
npm install --no-save --ignore-scripts playwright@1.62.1 exceljs@4.4.0 sql.js@1.13.0
node tools/check_pages.cjs http://127.0.0.1:8080/
```

## 可选 MySQL 运行方式

在装有 Docker Compose 的环境下，从项目根目录运行下列命令。初始化脚本首次创建 .env 并为装载和只读查询生成不同的本地口令。请保留与数据卷配套的 .env。

```powershell
py -3.13 -m tools.compose_env
docker compose up --build
```

访问 http://127.0.0.1:8721/ 。MySQL 初始化后，seed 服务写入模拟订单，web 服务以 analyst 用户开启只读事务。此配置默认使用规则解析。用 docker compose down 停止。已在 Windows 上验证 SQLite 和本地 Qwen3 路径，MySQL 8.4 已在 GitHub Actions 的 Ubuntu 环境用 Docker Compose 启动并验证。[集成检查](tools/check_mysql.py)核对 analyst 授权、23,366 笔订单、净额变化、追问及四表导出。[工作流](https://github.com/LPX443/ledgerlens-chatbi/actions/workflows/verify.yml)还会重复执行种子服务，检查初始化幂等性。

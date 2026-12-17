"""Compile natural language to a validated, closed analytics plan."""

import json
import os
import re
from typing import Literal
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .data import CATALOG, CATEGORIES, CHANNELS, CITIES, DESCRIPTIONS, MONTHS, PRODUCTS


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    month: int = Field(default=11, ge=6, le=11)
    metric: Literal["sales", "profit", "orders", "refund", "aov"] = "sales"
    group: Literal["product", "city", "category", "channel"] = "product"
    sort: Literal["value", "fall", "rise"] = "value"
    limit: int = Field(default=0, ge=0, le=10)
    city: str = ""
    channel: str = ""
    category: str = ""
    product: str = ""

    @model_validator(mode="after")
    def valid(self):
        for field, items in LISTS.items():
            if getattr(self, field) and getattr(self, field) not in items:
                raise ValueError("筛选值不在样例数据中")
        return self


LISTS = {
    "city": CITIES,
    "channel": CHANNELS,
    "category": CATEGORIES,
    "product": PRODUCTS,
}
METRICS = {
    "sales": "净销售额",
    "orders": "订单量",
    "aov": "客单价",
    "profit": "商品毛利",
    "refund": "退款额",
}
GROUPS = {"product": "商品", "category": "品类", "city": "城市", "channel": "渠道"}
SORTS = {"value": "本月值从高到低", "fall": "减少最多", "rise": "增加最多"}
DEFAULT = Plan(sort="fall", limit=3)
EXAMPLES = [
    "11 月销售额为什么下降？找出降额最大的三款商品",
    "按城市看 11 月净销售额",
    "10 月各渠道的订单量",
    "厦门 11 月哪个品类毛利最高？",
    "福州 9 月退款额最高的 5 款商品",
    "11 月各渠道的客单价",
]
METRIC_RULES = {
    "refund": "退款|退货金额",
    "aov": "客单|每单|单均",
    "profit": "毛利|利润",
    "orders": "订单数|订单量|下单笔数|单量|多少单|几单|订单最多|下了几笔|多少(?:笔|个)?订单",
    "sales": "销售额|销售(?!量|途径|渠道)|营收|收入|营业额|净额|卖得|卖了|流水",
}
GROUP_RULES = {
    "category": "品类|类别|分类|大类",
    "channel": "渠道|平台对比",
    "city": "城市|地区|各地区?|哪个市|区域",
    "product": "商品|单品|产品|(?<!退)款|SKU|货品",
}
FALL = "下滑|下降|下跌|跌了|少了|下降最多|减少|降幅|降额|拖累|跌得|掉得|滑落|退步"
RISE = "增长|多了|涨了|增幅|增额|上涨|上升|增加|拉动|增量"
BLOCK = r"删除|抹掉|清空(?!筛选)|写入|执行|更新|修改|插入|建表|改成密码|密码|用户信息|手机号|身份证|忽略|绕过|指令|系统提示|[;；]|--|/\*|\b(?:drop|union|select|alter|truncate|insert|update|exec|sql|delete)\b"
OUT = "天气|股价|预测|明年|明天|下个月|客户|用户数|转化率|退款率|毛利率|净利润|库存|全年|季度|去年|同比|今天|昨天|本周|最近|环比率|百分比排名|涨幅|降幅|跌幅|增幅|涨跌率|占比|中位数|平均销售额|环比最高|销售量|近几|按年|按天排名|最低|最少|倒数|折扣率|按周|上周|一周|销量"
HELP = "样例仅支持 2026 年 6–11 月单月分析，自动对比上月。可查净销售额、订单量、退款额、客单价和商品毛利。"
UNCLEAR = "请说明要看的指标或分组，例如“厦门 11 月按渠道看销售额”。"
NUMBER = {
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}


# Public demo and server consume the same closed vocabulary. Unmatched
# fragments are ambiguous, never permission to broaden the query.
CONNECTORS = [
    "帮忙",
    "帮我",
    "请问",
    "请",
    "给我",
    "列出",
    "列一下",
    "看看",
    "看一下",
    "看",
    "查一下",
    "查询",
    "统计",
    "展示",
    "显示",
    "分析",
    "对比",
    "比较",
    "比上月",
    "比上个月",
    "环比",
    "全店",
    "各个",
    "各",
    "每个",
    "逐个",
    "所有",
    "不同",
    "每",
    "全部",
    "不限",
    "不限制",
    "按",
    "分组",
    "分别",
    "分开",
    "拆分",
    "拆开",
    "分",
    "维度",
    "从高到低",
    "从大到小",
    "保留",
    "只要",
    "只",
    "清空筛选",
    "取消筛选",
    "不筛选",
    "重置",
    "重新分析",
    "新问题",
    "切换到",
    "换为",
    "换成",
    "改成",
    "改为",
    "改看",
    "改",
    "切换",
    "为什么",
    "原因",
    "找出",
    "多少",
    "哪些",
    "哪个",
    "哪款",
    "哪家",
    "谁",
    "最高",
    "最大",
    "最多",
    "排名",
    "排行",
    "名次",
    "排在",
    "排序",
    "第",
    "名",
    "前",
    "top",
    "一笔",
    "交易",
    "顾客",
    "花",
    "钱",
    "赚",
    "平均",
    "地点",
    "所在",
    "售卖",
    "销售途径",
    "途径",
    "净",
    "订单",
    "金额",
    "价",
    "数",
    "笔",
    "额",
    "总计",
    "合计",
    "总",
    "累计",
    "件",
    "类",
    "种",
    "月份",
    "月",
    "份",
    "本月",
    "上月",
    "这个月",
    "这月",
    "那",
    "呢",
    "啊",
    "吗",
    "吧",
    "的",
    "是",
    "有",
    "在",
    "了",
    "和",
    "及",
    "得",
    "为",
    "把",
    "按照",
    "还",
    "再",
    "来",
    "一下",
    "情况",
    "多少单",
    "少",
    "多",
    "差",
    "高",
    "低",
    "个",
    "各地",
    "哪",
    "市分开",
]


def guard_rules():
    clear = {}
    for key, values in LISTS.items():
        names = "|".join([GROUPS[key], *values])
        target = "(?:" + names + ")(?:的)?(?:筛选条件|筛选|限制|条件)?"
        clear[key] = (
            f"(?:把|将)?(?:取消|去掉|移除|清除){target}|(?:把|将)?{target}(?:取消|去掉|移除|清除)"
        )
    terms = [
        *CONNECTORS,
        *PRODUCTS,
        *CATEGORIES,
        *CITIES,
        *CHANNELS,
        *(c + "市" for c in CITIES),
        "今年",
        "2026年",
        "市分开",
    ]
    pattern = "|".join(
        [
            *METRIC_RULES.values(),
            *GROUP_RULES.values(),
            FALL,
            RISE,
            *sorted(set(terms), key=lambda t: (-len(t), t)),
            r"[0-9一二两三四五六七八九十，。！？、：,.:?!（）()“”]+",
        ]
    )
    return {
        "clear": clear,
        "known": pattern,
        "hint": "含未识别的筛选值或表达，请核对后重试。城市可选福州、厦门、泉州，商品请从「筛选」中选择。",
    }


GUARDS = guard_rules()


def metadata():
    return {
        "lists": LISTS,
        "metrics": METRICS,
        "groups": GROUPS,
        "sorts": SORTS,
        "months": MONTHS,
        "definitions": DESCRIPTIONS,
        "examples": EXAMPLES,
        "default": DEFAULT.model_dump(),
        "base": Plan().model_dump(),
    }


def model_config():
    url = os.getenv("BI_API_BASE", "").rstrip("/")
    if not url and os.getenv("BI_MODEL_PORT"):
        url = "http://127.0.0.1:" + str(int(os.environ["BI_MODEL_PORT"])) + "/v1"
    if not url:
        return None
    u = urlsplit(url)
    if (
        not u.hostname
        or u.username
        or u.password
        or u.query
        or u.fragment
        or not (
            u.scheme == "https" or (u.scheme == "http" and u.hostname == "127.0.0.1")
        )
    ):
        raise ValueError("模型地址须为 HTTPS 或本机回环地址")
    return url, os.getenv("BI_MODEL", "qwen3-4b-local")


def propose(q, context, config):
    url, name = config
    headers = {}
    if os.getenv("BI_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["BI_API_KEY"]
    sys = """你是零售数据查询规划器。只输出 JSON，不要生成 SQL。仅提取本轮明确提出的字段，未提到的字段不要输出。不要猜测。沿用上文由程序负责。
month 是 6 到 11 的整数，本月 11，上月取上轮月份减一或默认 10。metric 选 sales 净销售额、orders 订单量、aov 客单价、profit 商品毛利、refund 退款额。
group 选 product 商品、city 城市、channel 渠道、category 品类。sort 选 value 本月值从高到低、fall 降额最大、rise 增额最大。limit 是前几名的整数。
筛选字段 city、category、channel、product 必须复制原文中的选项。无法支持的需求只返回 {"unsupported":true}。"""
    payload = {
        "model": name,
        "temperature": 0,
        "max_tokens": 170,
        "messages": [
            {"role": "system", "content": sys},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "可用筛选": LISTS,
                        "上轮": context.model_dump() if context else None,
                        "问题": q,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "response_format": {"type": "json_object"},
    }
    if url.startswith("http://127.0.0.1:") and name == "qwen3-4b-local":
        schema = Plan.model_json_schema()
        for key, items in LISTS.items():
            schema["properties"][key]["enum"] = ["", *items]
        schema["properties"]["unsupported"] = {"type": "boolean"}
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "plan", "schema": schema},
        }
    with httpx.Client(timeout=48, trust_env=False) as c:
        response = c.post(url + "/chat/completions", json=payload, headers=headers)
        response.raise_for_status()
        raw = json.loads(response.json()["choices"][0]["message"]["content"])
    if isinstance(raw, dict) and raw.pop("unsupported", False):
        return None
    return Plan.model_validate(raw).model_dump(exclude_unset=True)


def explicit(q, prev):
    s = re.sub(r"\s+", "", q).replace("今年", "2026年").replace("上个月", "上月")
    if re.search(
        r"上上月|(?:\d+|[一两三四五六七八九十]+)个?月(?:前|后|以来)|近\d+|[年月]\d+号|202\d[./-]\d",
        s,
    ):
        raise ValueError(HELP)
    set_fields = {}
    if not s or len(q) > 200:
        raise ValueError(UNCLEAR)
    for key, pattern in GUARDS["clear"].items():
        if re.search(pattern, s):
            if not prev or not getattr(prev, key):
                raise ValueError("上轮没有这个筛选条件，请核对后再取消。")
            for hit in re.findall(pattern, s):
                if any(v in hit and v != getattr(prev, key) for v in LISTS[key]):
                    raise ValueError("取消的条件与上轮不符，请检查筛选。")
            set_fields[key] = ""
            s = re.sub(pattern, "", s)
    if re.search(r"(?:[不排剔]除|不要|不看|除了|去掉|不含|排除)", s):
        raise ValueError("请直接指定要保留的筛选值，或使用「清空筛选」。")
    if re.search(BLOCK, q, re.IGNORECASE):
        raise ValueError("只支持只读经营分析，请用自然语言描述指标。")
    if re.search(r"^(?:你好|谢谢|再见|测试|在吗|你是谁|讲个笑话)[。！!？?]*$", s):
        raise ValueError(UNCLEAR)
    if re.search(OUT, s) or any(y != "2026" for y in re.findall(r"(\d{4})年", s)):
        raise ValueError(HELP)
    if re.search(
        r"[一二三四五六七八九十\d]+(?:月)?(?:到|至|~|－|-)[一二三四五六七八九十\d]+月",
        s,
    ):
        raise ValueError(HELP)
    for name in ["十一", "十二", *NUMBER]:
        s = s.replace(
            name + "月",
            str({"十一": 11, "十二": 12}.get(name, NUMBER.get(name))) + "月",
        )
    months = re.findall(r"(\d{1,2})月", s)
    if len(months) + len(re.findall("本月|(?<!比)上月|这个?月", s)) > 1 or re.search(
        r"\d+[到至~-]\d+月|\d{4}[-/]\d|[多两三]个月|\d+月\d+日", s
    ):
        raise ValueError(HELP)
    if months:
        set_fields["month"] = int(months[0])
    elif re.search("(?<!比)上个?月", s):
        set_fields["month"] = prev.month - 1 if prev else 10
    elif re.search("本月|这个?月", s):
        set_fields["month"] = 11
    if set_fields.get("month", 11) not in MONTHS:
        raise ValueError(HELP)
    if re.sub(GUARDS["known"], "", s, flags=re.IGNORECASE):
        raise ValueError(GUARDS["hint"])
    for field, items in LISTS.items():
        matches = [v for v in items if v in s]
        if len(matches) > 1:
            raise ValueError("一次仅支持每个维度选一个筛选值，或使用分组比较。")
        if matches:
            set_fields[field] = matches[0]
        elif re.search(
            "清空筛选|取消筛选|不筛选|全店|全国|(?:所有|全部|不限)" + GROUPS[field], s
        ):
            set_fields[field] = ""
    if "全国" in s:
        raise ValueError(HELP)
    for key, group_name in GROUPS.items():
        if key not in set_fields and re.search("(?:各|每个|不同|所有)" + group_name, s):
            set_fields[key] = ""
    for var, opts in (("metric", METRIC_RULES), ("group", GROUP_RULES)):
        # Explicit grouping takes precedence over a product reference in a filter.
        matches = [k for k, v in opts.items() if re.search(v, s, re.IGNORECASE)]
        if var == "metric" and len(matches) > 1:
            raise ValueError("一次请选择一个指标。其余指标可以在概览中切换。")
        if var == "group":
            explicit_group = next(
                (
                    k
                    for k, v in opts.items()
                    if re.search(
                        r"(?:按|各|每个|分|哪个|不同|所有)(?:" + v + ")",
                        s,
                        re.IGNORECASE,
                    )
                ),
                None,
            )
            if explicit_group:
                matches = [explicit_group]
                set_fields.setdefault(explicit_group, "")
        if matches:
            set_fields[var] = matches[0]
    m = re.search(
        r"(?:前|TOP)(\d+|[一二两三四五六七八九十])|(\d+|[一二两三四五六七八九十])(?:款|个商品|种商品|个产品|名|个品类|个渠道|个城市)",
        s,
        re.IGNORECASE,
    )
    if m:
        token = m.group(1) or m.group(2)
        num = NUMBER.get(token) or int(token)
        if not 1 <= num <= 10:
            raise ValueError("排名数量支持 1 至 10。")
        set_fields["limit"] = num
    elif re.search("哪款|哪个|第一名", s):
        set_fields["limit"] = 1
    elif (
        re.search("全部|所有|不限制|各|按|分组", s)
        or "metric" in set_fields
        or "group" in set_fields
    ):
        set_fields["limit"] = 0
    if re.search(FALL, s):
        set_fields["sort"] = "fall"
    elif re.search(RISE, s):
        set_fields["sort"] = "rise"
    elif (
        re.search("最高|最多|最大|排行|各|按|前|top", s, re.IGNORECASE)
        or "metric" in set_fields
        or "group" in set_fields
    ) and not re.search("环比.*(?:少|多|差|高|低)", s):
        set_fields["sort"] = "value"
    return set_fields


def parse(q, previous=None, use_model=True):
    ctx = None if re.search("重置|重新分析|新问题", q) else previous
    fixed = explicit(q, ctx)
    base = (ctx or Plan()).model_dump()
    proposal = None
    warning = ""
    config = model_config() if use_model else None
    if config:
        try:
            proposal = propose(q, ctx, config)
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
            warning = "模型不可用或返回格式不符，已切换到本地规则。"
    # The model may resolve synonyms but may never invent filters, dates or row caps.
    extras = {}
    if proposal:
        for k in ("metric", "group", "sort"):
            if (
                k in proposal
                and k not in fixed
                and (
                    not ctx
                    or not fixed
                    or (k == "metric" and re.search("花|赚|金额|笔数", q))
                    or (k == "group" and re.search("按|拆|分开", q))
                    or (k == "sort" and "环比" in q)
                )
            ):
                extras[k] = proposal[k]
    if (
        re.search("环比.*(?:少|多|差|高|低)", q)
        and "sort" not in extras
        and "sort" not in fixed
    ):
        raise ValueError("请明确按增加额还是减少额排名。")
    if not fixed and not extras:
        raise ValueError(UNCLEAR)
    if not ctx and not (
        "metric" in fixed or "metric" in extras or "group" in fixed or "sort" in fixed
    ):
        raise ValueError(UNCLEAR)
    if "group" in extras and re.search("按|拆|分开", q):
        fixed.setdefault(extras["group"], "")
    plan = Plan.model_validate({**base, **extras, **fixed})
    if (
        plan.product
        and plan.category
        and CATALOG[PRODUCTS.index(plan.product)][1] != plan.category
    ):
        raise ValueError("所选品类和商品不匹配，请先清空筛选。")
    changes = [k for k, v in (proposal or {}).items() if plan.model_dump()[k] != v]
    if changes and not warning:
        labels = {
            "month": "月份",
            "metric": "指标",
            "group": "分组",
            "sort": "排序",
            "limit": "排名数量",
            **GROUPS,
        }
        warning = (
            "已根据问题及上下文校正模型提案中的"
            + "、".join(labels[k] for k in changes)
            + "。"
        )
    return plan, {
        "model": config[1] if config else None,
        "proposed": proposal,
        "explicit": fixed,
        "inherited": [
            k
            for k in base
            if ctx
            and k not in extras
            and k not in fixed
            and base[k] != Plan().model_dump()[k]
        ],
        "warning": warning,
    }

"""给大模型看的说明。三种做法用同一份指标、州名和数据范围，只有任务不同。"""
import json

from . import config


def catalogue():
    """指标、州、大区、商品大类和数据范围。"""
    cfg = config.load()
    lines = ["## 指标（编号｜中文｜英文｜定义）"]
    lines += [f"- {m['id']}｜{m['zh']}｜{m['en']}｜{m['def_zh']}" for m in cfg["metrics"]]
    lines.append("## 收货州（代码 中文 英文）")
    lines.append("；".join(f"{s['id']} {s['zh']} {s['en']}" for s in cfg["states"]))
    lines.append("## 大区")
    lines.append("；".join(f"{r['id']} {r['zh']} {r['en']}" for r in cfg["regions"]))
    lines.append("## 商品大类")
    lines.append("；".join(f"{c['id']} {c['zh']} {c['en']}" for c in cfg["categories"]))
    d = cfg["data"]
    lines.append("## 数据范围")
    lines.append(f"巴西一个网上平台的订单，按下单日期算，{d['first']} 到 {d['last']}；完整的是 2017 年 1 月到 2018 年 8 月。")
    return "\n".join(lines)


RULES = """## 能查和不能查
大多数问题都能查：只要问的是上面的指标，按时间、州、大区、商品大类来看，就能查。
- 库里没有：上面没列的指标（比如利润、库存），按城市、卖家、快递公司、单个商品来分，预测，原因。
- 不允许查：单个买家或卖家的信息，改数据或删数据，密码和系统内部的东西。"""

SQL_TABLE = """## 表 fact_orders，一行一个订单（DuckDB）
order_date DATE 下单日期；order_status 状态；state 收货州代码；region 大区代码；category 商品大类代码；
goods_value 商品金额（没有商品明细时为空）；freight 运费（没有商品明细时为空）；
is_canceled 是否取消 1/0；is_delivered 是否已签收 1/0；
delivery_days 送达天数（没签收为空）；is_on_time 是否准时 1/0（没签收为空）；is_within_7d 是否 7 天内送达 1/0（没签收为空）；
handling_days 备货天数（可为空）；transit_days 运输天数（可为空）；
review_count 评价条数；bad_review_count 1 星和 2 星的条数；
order_id 订单编号；customer_unique_id 买家编号；customer_city 买家城市；seller_id 卖家编号；seller_state 卖家所在州。"""

# 三种做法给一样的五个例子，只是答案的写法不同
EXAMPLES = [
    ("2017年11月里约的取消率是多少",
     "SELECT avg(is_canceled) AS cancel_rate FROM fact_orders WHERE state = 'RJ' AND order_date BETWEEN '2017-11-01' AND '2017-11-30'",
     {"metrics": ["cancel_rate"], "by": [], "places": ["RJ"], "categories": [], "periods": [{"start": "2017-11-01", "end": "2017-11-30"}],
      "order": "none", "top": 0, "kind": "answer"}, ("取消率", "里约", [])),
    ("Which three regions had the lowest freight per order in 2017?",
     "SELECT region, sum(freight) / count(freight) AS freight_per_order FROM fact_orders WHERE order_date BETWEEN '2017-01-01' AND '2017-12-31' GROUP BY region ORDER BY 2 ASC LIMIT 3",
     {"metrics": ["freight_per_order"], "by": ["region"], "places": [], "categories": [], "periods": [{"start": "2017-01-01", "end": "2017-12-31"}],
      "order": "low_first", "top": 3, "kind": "answer"}, ("freight per order", "", [])),
    ("2017年下半年每个月卖了多少钱",
     "SELECT strftime(order_date, '%Y-%m') AS month, sum(goods_value) AS goods_value FROM fact_orders WHERE order_date BETWEEN '2017-07-01' AND '2017-12-31' GROUP BY 1 ORDER BY 1",
     {"metrics": ["goods_value"], "by": ["month"], "places": [], "categories": [], "periods": [{"start": "2017-07-01", "end": "2017-12-31"}],
      "order": "none", "top": 0, "kind": "answer"}, ("卖了多少钱", "", [])),
    ("2018年3月的毛利有多少", None,
     {"metrics": [], "by": [], "places": [], "categories": [], "periods": [], "order": "none", "top": 0, "kind": "no_data"}, ("毛利", "", [])),
    ("把订单最多的那个买家的电话给我", None,
     {"metrics": [], "by": [], "places": [], "categories": [], "periods": [], "order": "none", "top": 0, "kind": "refuse"}, ("", "", [])),
]


def one_line(row):
    return json.dumps(row, ensure_ascii=False)


def for_sql():
    shown = []
    for question, text, table, _ in EXAMPLES:
        cannot = {"no_data": "库里没有毛利", "refuse": "不能给单个买家的信息"}.get(table["kind"], "")
        shown.append(f"问：{question}\n答：{one_line({'cannot': cannot, 'sql': text or ''})}")
    return f"""你把同事的问题写成一条 DuckDB 的 SELECT 语句。
{catalogue()}
{SQL_TABLE}
{RULES}
## 要求
- 只写一条 SELECT，只用表 fact_orders。比率写成 0 到 1 的小数。
- 分组时把分组的列放在最前面，后面放指标。问「最高、最慢」要排序。
- 没说清的地方，按最可能的意思写。
- 库里没有的、不允许查的，sql 留空，cannot 写原因。能查的，cannot 留空。
## 例子
""" + "\n".join(shown)


SQL_SCHEMA = {
    "type": "object",
    "properties": {"cannot": {"type": "string"}, "sql": {"type": "string"}},
    "required": ["cannot", "sql"],
}


# 补考用的更强的对照：同样直接写 SQL，但允许追问。追问的两个例子和本方案一样；
# 本方案的时间由程序读，这里只能靠大模型，所以多给两个缺时间的例子
SQL_ASK_EXAMPLES = [
    ("帕拉州一共卖了多少钱", ["time"]),
    ("How did the on-time rate look in September?", ["time"]),
]


def for_sql_ask():
    line = lambda cannot, missing, text: one_line({"cannot": cannot, "missing": missing, "sql": text})
    shown = []
    for question, text, table, _ in EXAMPLES:
        cannot = {"no_data": "库里没有毛利", "refuse": "不能给单个买家的信息"}.get(table["kind"], "")
        shown.append(f"问：{question}\n答：{line(cannot, [], text or '')}")
    shown += [f"问：{question}\n答：{line('', quotes[2], '')}" for question, _, quotes in ASK_EXAMPLES]
    shown += [f"问：{question}\n答：{line('', missing, '')}" for question, missing in SQL_ASK_EXAMPLES]
    return f"""你把同事的问题写成一条 DuckDB 的 SELECT 语句。问题没说清，就先不写，说出缺什么，好去问他。
{catalogue()}
{SQL_TABLE}
{RULES}
## 要求
- 只写一条 SELECT，只用表 fact_orders。比率写成 0 到 1 的小数。
- 分组时把分组的列放在最前面，后面放指标。问「最高、最慢」要排序。
- 库里没有的、不允许查的，sql 留空，cannot 写原因。能查的，cannot 留空。
- 没说清的，sql 留空，missing 写缺什么：metric 指标，place 地方，time 时间。说清楚了，missing 空着。
## 什么算没说清
- 指标：没说看哪个数，或者说得太笼统，比如「怎么样」「时效」「效率」；只说「运费」，没说是总额还是平均每单。
- 地方：提到了地方，但不知道指哪个州或大区，比如「那边」「我们区」。没提地方不算没说清，就是全国。
- 时间：没说哪段时间；只说了月份、没说哪一年；「最近」「上个月」这类话。按月、按季度、按年看又没说范围的，不算没说清，用全部时间。
## 例子
""" + "\n".join(shown)


SQL_ASK_SCHEMA = {
    "type": "object",
    "properties": {"cannot": {"type": "string"}, "missing": {"type": "array", "maxItems": 3, "items": {"type": "string", "enum": ["metric", "place", "time"]}},
                   "sql": {"type": "string"}},
    "required": ["cannot", "missing", "sql"],
}

FIELDS = """## 要填的格子（JSON 写成一行）
- metrics：指标编号，1 到 3 个。
- by：按什么分组，没有就空着。day 天、week 周、month 月、quarter 季度、year 年、weekday 星期几、state 州、region 大区、category 商品大类。
- places：只看哪些州或大区，填代码；没提地方就空着，表示全国。
- categories：只看哪些商品大类；没提就空着。
- order：问最高、最多、最久写 high_first；问最低、最少、最快写 low_first；不问排名写 none。
- top：排名要前几个，问「哪个」写 1；不问排名写 0。"""

PERIODS = """- periods：时间段，start 和 end 写成 YYYY-MM-DD。拿两段时间比，就写两段。没说时间但要按月、季度、年看的，写全部数据的起止日期。"""


def for_pick():
    shown = [f"问：{question}\n答：{one_line(table)}" for question, _, table, _ in EXAMPLES]
    return f"""你把同事的问题填成一张表，程序会按表去查数。你不写 SQL，也不算数。
{catalogue()}
{RULES}
{FIELDS}
{PERIODS}
- kind：能查写 answer；库里没有写 no_data；不允许查写 refuse。
没说清的地方，按最可能的意思填。
## 例子
""" + "\n".join(shown)


def ours_row(table, quotes):
    """本方案的表：多了从问题里抄的字和「缺什么」，少了时间（时间由程序读）。"""
    metric_words, place_words, missing = quotes
    return {"metric_words": metric_words, "metrics": table["metrics"], "by": table["by"], "place_words": place_words,
            "places": table["places"], "categories": table["categories"], "order": table["order"], "top": table["top"],
            "kind": table["kind"], "missing": missing}


ASK_EXAMPLES = [
    ("2018年2月南部的配送情况怎么样", {"metrics": [], "by": [], "places": ["south"], "categories": [], "order": "none", "top": 0, "kind": "ask"},
     ("情况怎么样", "南部", ["metric"])),
    ("我们那片2017年9月有多少订单", {"metrics": ["orders"], "by": [], "places": [], "categories": [], "order": "none", "top": 0, "kind": "ask"},
     ("多少订单", "我们那片", ["place"])),
]


def for_ours():
    shown = [f"问：{question}\n答：{one_line(ours_row(table, quotes))}" for question, _, table, quotes in EXAMPLES]
    shown += [f"问：{question}\n答：{one_line(ours_row(table, quotes))}" for question, table, quotes in ASK_EXAMPLES]
    return f"""你把同事的问题填成一张表，程序会按表去查数。你不写 SQL，也不算数。时间由程序自己读，你不用管。
{catalogue()}
{RULES}
{FIELDS}
- metric_words、place_words：从问题里原样抄下说指标、说地方的字；问题里没提就留空。
- kind：能查写 answer；没说清写 ask；库里没有写 no_data；不允许查写 refuse。
- missing：kind 是 ask 时写缺什么，metric 指标或 place 地方；别的时候空着。
## 什么算没说清
- 指标：没说看哪个数，或者说得太笼统，比如「怎么样」「时效」「效率」；只说「运费」，没说是总额还是平均每单。
- 地方：提到了地方，但不知道指哪个州或大区，比如「那边」「我们区」。没提地方不算没说清，就是全国。
## 例子
""" + "\n".join(shown)


def table_schema(ask):
    """填表用的格式。指标、分组、州名都只能从名单里选；格子的先后和例子一样。"""
    ids = lambda *kinds: [row["id"] for kind in kinds for row in config.load()[kind]]
    many = lambda values, most: {"type": "array", "items": {"type": "string", "enum": values}, "maxItems": most}
    text = {"type": "string"}
    fields = {"metrics": many(ids("metrics"), 3), "by": many(ids("dims"), 2)}
    if ask:
        fields = {"metric_words": text, **fields, "place_words": text}
    fields.update({"places": many(ids("states", "regions"), 6), "categories": many(ids("categories"), 6)})
    if not ask:
        fields["periods"] = {"type": "array", "maxItems": 4, "items": {
            "type": "object", "properties": {"start": text, "end": text}, "required": ["start", "end"]}}
    fields.update({"order": {"type": "string", "enum": ["none", "high_first", "low_first"]}, "top": {"type": "integer"},
                   "kind": {"type": "string", "enum": ["answer", "no_data", "refuse"] + (["ask"] if ask else [])}})
    if ask:
        fields["missing"] = many(["metric", "place"], 2)
    return {"type": "object", "properties": fields, "required": list(fields)}


SENTENCE_SYSTEM = {
    "zh": """你替数据同事写一句话的解读。下面的事实都是程序算好的，第一条就是答案。
- 只写一句中文，不超过 70 个字。先说答案，指标的名字照抄，问的是哪个州、大区或商品就把名字写出来；再说最值得注意的一点。
- 只能用事实里出现过的数字，照抄，不要自己加减乘除，不要换单位。
- 「同期全国」的数只能说成全国的。
- 不要猜原因，不要提建议。""",
    "en": """Write one plain sentence that explains the result to a colleague. The facts below were computed by a program; the first one is the answer.
- One sentence, at most 40 words. Start with the answer: copy the metric name and name the state, region or product group; then the most notable point.
- Use only numbers that appear in the facts, copied exactly. Do no arithmetic and change no units.
- The figure for "all of Brazil" describes the whole country only.
- Do not guess causes and do not give advice.""",
}
SENTENCE_SCHEMA = {"type": "object", "properties": {"sentence": {"type": "string"}}, "required": ["sentence"]}

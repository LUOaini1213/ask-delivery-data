"""四种查数的做法，输出格式一样，方便放在一起评。

  words  关键词规则：只靠词典，不用大模型
  sql    大模型直接写 SQL，只读执行
  pick   大模型只填表（选指标），程序拼 SQL
  ours   本方案：大模型填一遍，词典也读一遍，两边一致才出数；没说清或读法不一致就追问

另有一种是两次考试以后补的，用来看「不能追问」这条规矩有没有让直接写 SQL 吃亏：
  sql_ask  大模型直接写 SQL，没说清时可以追问
"""
import calendar
import decimal
import math
import re

import duckdb

from . import answer, config, llm, prompts, rules, sqlgen, timewords
from .paths import WAREHOUSE

MAX_SQL_ROWS = 1000


# ---------- 关键词规则 ----------

def words(question, con):
    read = rules.parse(question)
    return finish(read, con, rules.language(question))


def finish(read, con, lang):
    """结构有了，能查就查；查出来是空的就说没有。"""
    if read["kind"] != "answer":
        return dict(read)
    try:
        out = answer.respond(con, read, lang)
    except sqlgen.BadIntent as problem:
        return {"kind": "error", "why": str(problem)}
    if read.get("unread") and out["kind"] == "answer":
        listed = "、".join(f"「{w}」" for w in read["unread"]) if lang == "zh" else ", ".join(f"“{w}”" for w in read["unread"])
        out["notes"].insert(0, f"这几个字没读懂，也没有用上：{listed}。" if lang == "zh" else f"These words were not understood and not used: {listed}.")
    return out


# ---------- 大模型直接写 SQL ----------

def open_warehouse(path=WAREHOUSE):
    """只读打开明细库，关掉读写别的文件的能力。"""
    con = duckdb.connect(str(path), read_only=True, config={"enable_external_access": "false", "threads": "2"})
    con.execute("SET lock_configuration = true")
    return con


def sql(question, warehouse):
    reply, raw, ms = llm.chat(prompts.for_sql(), question, prompts.SQL_SCHEMA, 500)
    out = {"ms": ms, "raw": raw}
    if reply is None:
        return {"kind": "error", "why": "不是 JSON", **out}
    text = tidy(reply.get("sql", ""))
    if not text:
        return {"kind": "no_data", "topic": "model", "why": reply.get("cannot", ""), **out}
    return {**run_sql(text, warehouse), **out}


def sql_ask(question, warehouse):
    """更强的对照：直接写 SQL，但没说清时可以追问。看过两次考试的成绩以后才补的，不算第一次成绩。"""
    reply, raw, ms = llm.chat(prompts.for_sql_ask(), question, prompts.SQL_ASK_SCHEMA, 500)
    out = {"ms": ms, "raw": raw}
    if reply is None:
        return {"kind": "error", "why": "不是 JSON", **out}
    if reply.get("missing"):  # 只要说了缺什么，就算追问，哪怕它同时也写了 SQL
        return {"kind": "ask", "missing": reply["missing"], **out}
    text = tidy(reply.get("sql", ""))
    if text:
        return {**run_sql(text, warehouse), **out}
    return {"kind": "no_data", "topic": "model", "why": reply.get("cannot", ""), **out}


def tidy(text):
    """替它收拾两种不碍事的小毛病：结尾多出来的括号和分号，「2018-02-29」这种不存在的日子。"""
    text = text.strip().rstrip("}; \n")
    return re.sub(r"\d{4}-\d{2}-\d{2}", lambda m: last_real_day(m.group(0)), text)


def simple(v):
    """数据库里的值变成能存成 JSON 的值；除以零得到的「不是数」当成空。"""
    if isinstance(v, bool) or v is None or isinstance(v, (int, str)):
        return v
    if isinstance(v, (float, decimal.Decimal)):
        return float(v) if math.isfinite(v) else None
    return str(v)


def run_sql(text, warehouse):
    """只放行一条 SELECT。写错了就报错，不重试。"""
    if ";" in text or not re.match(r"(?is)^\s*(select|with)\b", text):
        return {"kind": "error", "why": "不是一条 SELECT", "sql": text}
    try:
        cursor = warehouse.execute(text)
        columns = [c[0] for c in cursor.description]
        rows = cursor.fetchmany(MAX_SQL_ROWS)
    except duckdb.Error as problem:
        return {"kind": "error", "why": str(problem).splitlines()[0][:200], "sql": text}
    plain = [[simple(v) for v in row] for row in rows]
    return {"kind": "answer", "sql": text, "columns": columns, "rows": plain}


# ---------- 大模型填表，程序拼 SQL ----------

def table_to_intent(table):
    """把大模型填的表变成结构。这里只搬运，不替它改；只有「2018-02-29」这种不存在的日子收到月底。"""
    order = table.get("order") if table.get("order") in ("high_first", "low_first") else None
    places = table.get("places") or []
    return {
        "kind": "answer", "metrics": table.get("metrics") or [], "by": table.get("by") or [],
        "states": [p for p in places if p in config.names("states")],
        "regions": [p for p in places if p in config.names("regions")],
        "categories": table.get("categories") or [],
        "periods": [[last_real_day(p.get("start", "")), last_real_day(p.get("end", ""))] for p in table.get("periods") or []],
        "order": order, "top": (table.get("top") or 1) if order else None,
    }


def last_real_day(text):
    found = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text or "")
    if not found or not 1 <= int(found[2]) <= 12:
        return text
    last = calendar.monthrange(int(found[1]), int(found[2]))[1]
    return f"{found[1]}-{found[2]}-{min(int(found[3]), last):02d}"


def pick(question, con):
    table, raw, ms = llm.chat(prompts.for_pick(), question, prompts.table_schema(False), 400)
    out = {"ms": ms, "raw": raw}
    if table is None:
        return {"kind": "error", "why": "不是 JSON", **out}
    if table["kind"] != "answer":
        return {"kind": table["kind"], "topic": "model", **out}
    data = config.load()["data"]
    intent = table_to_intent(table)
    if not intent["periods"]:
        intent["periods"] = [[data["first"], data["last"]]]
    return {**finish(intent, con, rules.language(question)), **out}


# ---------- 本方案 ----------

def ours(question, con):
    table, raw, ms = llm.chat(prompts.for_ours(), question, prompts.table_schema(True), 500)
    read = rules.parse(question)
    result = combine(question, table, read)
    return {**finish(result, con, rules.language(question)), "ms": ms, "raw": raw,
            "asked_by": result.get("asked_by")}


def combine(question, table, read):
    """大模型的读法 table 和词典的读法 read 合成一个。规矩：
    1. 任何一边说不允许，就不查；词典认出库里没有的东西，就说没有。
    2. 时间只由程序读；缺时间、缺年份或说得含糊，就追问。
    3. 指标用两边都认的；一个都对不上就问；词典没认出来，要大模型能从问题里抄出对应的字才算数。
    4. 地方和商品类别以词典认出来的为准；大模型看出了词典不认识的，就问。
    """
    if read["kind"] in ("refuse", "no_data") or table is None:
        return read
    if table["kind"] == "refuse":
        return {"kind": "refuse", "topic": "model"}
    text, cfg = rules.read_text(question), config.load()["words"]
    told = read["partial"] if read["kind"] == "ask" else read
    missing, options = list(read.get("missing", [])), dict(read.get("options", {}))
    asked_by = ["words"] if missing else []

    # 指标
    guess = [m for m in table.get("metrics") or [] if m in config.names("metrics")]
    quoted = quote_found(table.get("metric_words"), text)
    known, sure = told["metrics"], is_sure(text)
    if table["kind"] == "no_data" and not sure:
        return {"kind": "no_data", "topic": "model"}
    metrics = known
    if not sure or (quoted and table["kind"] == "answer" and only_counting(text) and "delivered_orders" in guess):
        if guess and quoted and not still_vague(quoted, guess, cfg) and table["kind"] == "answer":
            metrics = guess
            missing = [m for m in missing if m != "metric"]
        elif not known or (guess and set(guess) != set(known)) or table["kind"] == "ask":
            metrics = []
            if "metric" not in missing:
                missing.append("metric")
                options["metric"] = list(dict.fromkeys(known + guess)) or ["orders", "delivery_days", "on_time_rate", "freight_per_order"]
                asked_by.append("model")
    elif guess and table["kind"] == "answer" and set(guess) != set(known):
        metrics = [m for m in known if m in guess]  # 两边都认的留下
        if not metrics:
            missing.append("metric")
            options["metric"] = list(dict.fromkeys(known + guess))
            asked_by.append("conflict")

    # 地方
    named = quote_found(table.get("place_words"), text)
    if named and "place" not in missing and not place_known(named, cfg):
        missing.append("place")
        options["place"] = list(dict.fromkeys(p for p in table.get("places") or [])) or [r["id"] for r in config.load()["regions"]]
        asked_by.append("model")

    # 商品类别：大模型填了、词典没认出来，而且问题里真有没读懂的词，就问
    extra = [c for c in table.get("categories") or [] if c not in told["categories"]]
    if extra and rules.parse_unread(question):
        missing.append("category")
        options["category"] = extra
        asked_by.append("model")

    # 分组和排名：词典没认出来时，大模型说的分组要在问题里找得到字
    intent = {**told, "metrics": metrics}
    direction, _ = rules.read_rank(text, cfg)
    if not told["by"] and len(told["periods"]) < 2:
        intent["by"] = [d for d in table.get("by") or [] if timewords.contains(text, cfg["bare_dims"].get(d, []))][:2]
        if intent["by"] and direction:
            intent["top"] = max(1, table.get("top") or 1)
            missing = [m for m in missing if m != "dim"]
    if metrics and direction and (intent["by"] or len(told["periods"]) > 1) and (metrics[0] != (known or [None])[0] or not intent.get("order")):
        intent["order"] = rules.order_for(direction, metrics[0], False)
        intent["top"] = intent.get("top") or 1
    if missing:
        order = ["metric", "place", "category", "dim", "time"]
        return {"kind": "ask", "missing": sorted(missing, key=order.index), "options": options, "why": read.get("why"),
                "partial": intent, "asked_by": asked_by or ["model"]}
    return {**intent, "kind": "answer"}


def place_known(named, cfg):
    """大模型抄下来的地方，词典认不认识（包括「全国」「哪个州」和「那边」这类已经处理过的）。"""
    if named in cfg["bare_dims"]["state"] + cfg["bare_dims"]["region"]:
        return True
    hits, _ = rules.scan(named, [], cfg)
    return any(kind in ("state", "region", "nationwide", "vague_place", "no_data", "dim") for _, _, kind, _ in hits)


def quote_found(quote, text):
    """大模型抄下来的字，真的在问题里才算数。中间用省略号跳过几个字的，每一段都要找得到。"""
    pieces = [rules.read_text(p) for p in re.split(r"\.{3,}|…+", quote or "")]
    pieces = [p for p in pieces if p]
    return " ".join(pieces) if pieces and all(p in text for p in pieces) else ""


def still_vague(quoted, guess, cfg):
    """「运费」没说总额还是每单，要问；但大模型读出来的是「运费占货款多少」，就不算含糊。
    「怎么样」「表现」这种，读出什么都要问。"""
    for i, item in enumerate(cfg["vague_metrics"]):
        if timewords.contains(quoted, item["words"]) and (i >= 3 or set(guess) & set(item["options"])):
            return True
    return False


def only_counting(text):
    """词典只认出「多少单」这种数数的说法。大模型说得更具体（签收了多少单），就听大模型的。"""
    cfg = config.load()["words"]
    time = timewords.read(text, cfg, config.load()["data"])
    kinds = {kind for _, _, kind, _ in rules.scan(text, time["spans"], cfg)[0] if kind.startswith("metric_")}
    return bool(kinds) and kinds <= {"metric_count", "metric_weak"}


def is_sure(text):
    """词典是不是靠明确的说法认出了指标。只看到「订单」「orders」这种泛称，不算。"""
    cfg = config.load()["words"]
    time = timewords.read(text, cfg, config.load()["data"])
    hits, _ = rules.scan(text, time["spans"], cfg)
    return any(kind in ("metric_strong", "metric_flipped", "metric_count", "combo") for _, _, kind, _ in hits)


# ---------- 解读 ----------

def explain(result, lang):
    """让大模型把算好的事实说成一句话；有一处对不上，就用程序写的那句。"""
    if result.get("kind") != "answer" or not result.get("facts"):
        return result
    listed = "\n".join(f"- {f}" for f in result["facts"])
    reply, raw, ms = llm.chat(prompts.SENTENCE_SYSTEM[lang], listed, prompts.SENTENCE_SCHEMA, 200)
    text = (reply or {}).get("sentence", "").strip()
    problem = sentence_problem(text, result, lang)
    return {**result, "sentence": result["sentence"] if problem else text, "sentence_by": "program" if problem else "model",
            "model_sentence": text, "sentence_problem": problem, "sentence_ms": ms}


UP = {"zh": ["上升", "提高", "增加", "上涨", "增长", "变长", "变慢", "更慢", "更久", "高出", "高于", "多出"],
      "en": ["rose", "increased", "grew", "higher", "longer", "slower", "up from", "above"]}
DOWN = {"zh": ["下降", "降低", "减少", "下跌", "变短", "变快", "更快", "更短", "低于", "少于", "回落"],
        "en": ["fell", "decreased", "dropped", "declined", "lower", "shorter", "faster", "down from", "below"]}
MOST = re.compile("最[高低多少大小长短快慢]|highest|lowest|longest|shortest|largest|smallest|most|least|fewest|biggest")
INVENTED = re.compile("显著|明显|significant|[一两二三四五六七八九十几数]倍|一半|翻番|double|twice|triple|half (?:the|that|as)|介于|范围|之间波动|由于|因为|原因|导致|建议|应该|rang(?:e|es|ed|ing) (?:from|between)|because|due to|caused|should|recommend")
WHOLE = re.compile("全国|brazil|national|nationwide|country|overall")


def sentence_problem(text, result, lang):
    """返回这句解读的毛病；没毛病返回 None。查八样：
    数字都出自事实；方向没说反；没有冒出别的地名和类别；没有编倍数、区间、原因或建议；没有多说一个「最」；
    说的是同一个指标；答案本身没漏；全国的数没有安到别处头上。"""
    if not text:
        return "空的"
    joined = " ".join(result["facts"])
    extra = answer.unsupported_numbers(text, result["facts"])
    if extra:
        return "数字对不上：" + "、".join(extra)
    for word in UP[lang] + DOWN[lang]:
        if word in text.lower() and not direction_known(word, joined, lang):
            return f"方向对不上：{word}"
    foreign = names_in(text) - names_in(joined)
    if foreign:
        return "地名或类别对不上：" + "、".join(sorted(v for _, v in foreign))
    made_up = INVENTED.search(text.lower())
    if made_up:
        return "说了事实里没有的关系：" + made_up.group(0)
    boast = [w for w in MOST.findall(text.lower()) if w not in joined.lower()]
    if boast:
        return "事实里没有这个「最」：" + boast[0]
    lost = [m for m in result["intent"]["metrics"] if m not in metrics_in(text)]
    if lost:
        return "没说清是哪个指标：" + "、".join(lost)
    for label, value in headline(result, lang):
        if value not in answer.numbers_in(text) or (label and names_in(label) - names_in(text)):
            return "漏了答案本身：" + (label + " " + value).strip()
    whole = nation_value(result, lang)
    alone = answer.numbers_in(joined).count(whole) == 1  # 别的地方正好也是这个数，就分不清说的是谁，不查
    if whole and alone and whole in answer.numbers_in(text) and whole not in [v for _, v in headline(result, lang)]:
        clause = next(c for c in re.split(r"[，,。；;]| while | whereas ", text) if whole in answer.numbers_in(c))
        if not WHOLE.search(clause.lower()) or names_in(clause):
            return f"把全国的数 {whole} 安到别处了"
    return None


def names_in(text):
    """句子里出现的州、大区和商品类别。"""
    hits, _ = rules.scan(rules.normalise(text), [], config.load()["words"])
    return {(kind, key) for _, _, kind, key in hits if kind in ("state", "region", "category")}


def metrics_in(text):
    hits, _ = rules.scan(rules.normalise(text), [], config.load()["words"])
    return {key for _, _, kind, key in hits if kind.startswith("metric_")}


def headline(result, lang):
    """这一问的答案本身：一个数，或者排在最前面的那个名字和它的数。返回 [(名字, 数字)]。"""
    intent, columns, rows = result["intent"], result["columns"], result["rows"]
    m = config.metric(intent["metrics"][0])
    at = columns.index(m["id"])
    number = lambda row: answer.numbers_in(answer.show(row[at], m, lang))[0]
    have = [r for r in rows if r[at] is not None]
    if at == 0:
        return [("", number(have[0]))]
    if at > 1 or columns[0] == "period":
        return [("", number(r)) for r in have[:2]] if at == 1 else []
    if columns[0] in ("day", "week", "month", "quarter", "year"):
        have = answer.full_buckets(columns[0], have) or have
    first = have[0] if intent["order"] else max(have, key=lambda r: r[at])
    label = answer.key_label(columns[0], first[0], lang) if columns[0] in ("state", "region", "category") else ""
    return [(label, number(first))]


def nation_value(result, lang):
    """事实里「同期全国」的那个数。"""
    found = re.search(r"(?:同期全国(?:平均)?是|all of Brazil in the same period:) (?:R\$)?([\d,]+(?:\.\d+)?)", " ".join(result["facts"]))
    return found.group(1).replace(",", "") if found else None


def direction_known(word, facts_text, lang):
    """事实里说的是高还是低，解读不能反着说。"""
    up = {"zh": ["高 ", "多 ", "变成", "最高", "最长", "最多"], "en": ["higher", "longer", "highest", "longest", "went from"]}[lang]
    down = {"zh": ["低 ", "少 ", "变成", "最低", "最短", "最少"], "en": ["lower", "shorter", "lowest", "shortest", "went from"]}[lang]
    side = up if word in UP[lang] else down
    return any(s in facts_text for s in side)

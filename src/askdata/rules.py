"""规则版：靠一份词典把问题变成「指标、分组、筛选、时间」的结构。不用大模型，网页里也能跑。

结果的 kind 有四种：
  answer   能查，后面由程序拼 SQL
  ask      没说清，要追问；missing 写明缺哪几样
  no_data  库里没有
  refuse   不允许查（个人信息、改数据、系统内部）
"""
import re
import unicodedata

from . import config, timewords

CJK = "\u4e00-\u9fff"
CJK_ANY = re.compile(f"[{CJK}]")
EN_MONTHS = "|".join(sorted(timewords.EN_MONTH, key=len, reverse=True))
EN_PART = rf"{EN_MONTHS}|q[1-4]|h[12]"
MONTH_RANGE = rf"(?<![a-z])({EN_PART}) ?[-\u2013] ?({EN_PART})(?![a-z0-9])"  # Feb-May 是从二月到五月，Q1-Q2 是两个季度连着
SAFE_CODES = ("SP", "RJ", "MG", "RS", "PR", "SC", "BA", "DF", "PE", "MT", "MS")
TOP_CN = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
TOP_EN = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
TOP_PATTERNS = [
    (r"(?:前|头)(\d{1,2}|[一二两三四五六七八九十])(?=名|位|个(?!月)|大|的|州|地区|区域|品类|$|[,?。])", "high"),
    (r"(?<![a-z0-9])(?:top|first) (\d{1,2}|two|three|four|five|six|seven|eight|nine|ten)(?![a-z0-9])(?! months| quarters| weeks| days| half)", "high"),
    (r"(?:倒数|垫底的?)第?(\d{1,2}|[一二两三四五六七八九十])", "low"),
    (r"(?:后|末)(\d{1,2}|[一二两三四五六七八九十])(?=名|位)", "low"),
    (r"(?<![a-z0-9])bottom (\d{1,2}|two|three|four|five|six|seven|eight|nine|ten)(?![a-z0-9])", "low"),
    (r"(\d{1,2}|[二两三四五六七八九十])个(?:州|大区|地区|区域|品类|类别|大类|商品|系列|月份|季度)", None),
    (r"(?<![a-z0-9])(\d{1,2}|two|three|four|five|six|seven|eight|nine|ten) (?:[a-z]+ )?(?:states|regions|months|categories|product groups|product categories)(?![a-z])", None),
]


def normalise(text):
    """全角变半角，大写变小写，去掉重音符号，去掉中文两边的空格，连字符变空格。"""
    text = unicodedata.normalize("NFKC", text).lower()
    text = "".join(c for c in unicodedata.normalize("NFD", text) if not "\u0300" <= c <= "\u036f")
    text = unicodedata.normalize("NFC", text).replace("\u2019", "'")
    text = re.sub(MONTH_RANGE, r"\1 to \2", text)
    text = re.sub(r"([a-z0-9])-(?=[a-z])", r"\1 ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(f"(?<=[{CJK}]) | (?=[{CJK}])", "", text)


def spell_out(question):
    """「SP」「RJ」这种大写的州代码换成州名。整句都是大写时，TO、GO、AM 这些像单词的分不清，只换不会认错的。"""
    names = {s["id"]: s["en"] for s in config.load()["states"]}
    if re.search(r"[A-Z]{4,}", question):
        names = {k: v for k, v in names.items() if k in SAFE_CODES}
    return re.sub(rf"(?<![A-Za-z0-9])(?<!\d )(?:{'|'.join(names)})(?![A-Za-z0-9])(?! ?region)", lambda m: names[m.group(0)], question)


def read_text(question):
    """读问题以前的准备：先换州代码，再统一写法。"""
    return normalise(spell_out(question))


def language(text):
    return "zh" if re.search(f"[{CJK}]", text) else "en"


def entries(words):
    """把词典摊平成 [(说法, 类别, 编号)]，长的在前；一样长的按这里的先后。"""
    rows = [(p, "neutral", "word") for p in words["neutral"]]
    for group in ("refuse", "no_data"):
        for item in words[group]:
            rows += [(p, group, item["id"]) for p in item["words"]]
    rows += [(p, "combo", p) for p in words["combo"]]
    for metric_id, lists in words["metrics"].items():
        for level in ("strong", "flipped", "count", "weak"):
            rows += [(p, f"metric_{level}", metric_id) for p in lists.get(level, [])]
    rows += [(p, "yoy", "") for p in words["yoy"]] + [(p, "mom", "") for p in words["mom"]]
    for state, phrases in words["states"].items():
        rows += [(p, "state", state) for p in phrases]
    for region, phrases in words["regions"].items():
        rows += [(p, "region", region) for p in phrases]
    rows += [(p, "nationwide", "") for p in words["nationwide"]]
    rows += [(p, "vague_place", "") for p in words["vague_places"]]
    for dim, phrases in words["dims"].items():
        rows += [(p, "dim", dim) for p in phrases]
    for category, phrases in words["categories"].items():
        rows += [(p, "category", category) for p in phrases]
    for i, item in enumerate(words["vague_metrics"]):
        rows += [(p, "vague_metric", str(i)) for p in item["words"]]
    order = {id(row): i for i, row in enumerate(rows)}
    return sorted(rows, key=lambda row: (-len(row[0]), order[id(row)]))


_entries = None


def scan(text, spans, words):
    """在问题里找词典里的说法。长的先占位，占过的字不再用。spans 是时间词已经占掉的位置。"""
    global _entries
    if _entries is None:
        _entries = entries(words)
    used = [False] * len(text)
    for a, b in spans:
        for i in range(a, b):
            used[i] = True
    hits = []

    def claim(a, b, kind, key):
        if any(used[a:b]):
            return
        for i in range(a, b):
            used[i] = True
        hits.append((a, b, kind, key))

    set_aside(text, words, claim, used)
    for item in words["no_data"]:
        for pattern in item.get("patterns", []):
            for m in re.finditer(pattern, text):
                claim(m.start(), m.end(), "no_data", item["id"])
    for phrase, kind, key in _entries:
        start = text.find(phrase)
        while start >= 0:
            end = start + len(phrase)
            left = start == 0 or not (timewords.is_latin(phrase[0]) and timewords.is_latin(text[start - 1]))
            right = end == len(text) or not (timewords.is_latin(phrase[-1]) and timewords.is_latin(text[end]))
            if left and right:
                claim(start, end, kind, key)
            start = text.find(phrase, start + 1)
    return sorted(prefer_patterns(text, hits, words, used)), used


def set_aside(text, words, claim, used):
    """补充说明里的词不当成要查的指标。但「除了圣保罗」是真的要排除，这里做不到，就说没有。"""
    places = [p for kind in ("states", "regions", "categories") for phrases in words[kind].values() for p in phrases]
    for pattern in words["asides"]["exclude"]:
        for m in re.finditer(pattern, text):
            end = next((i for i in range(m.start(), m.end()) if used[i]), m.end())  # 「除了圣保罗 2018 年」：碰到时间词就停
            if timewords.contains(text[m.start():end], places):
                claim(m.start(), end, "no_data", "exclude")
            elif end > m.start():
                claim(m.start(), end, "neutral", "")
    for m in re.finditer(words["asides"]["exclude_after"], text):  # 「里约以外的地区」：前面是地名才算
        place = max((p for p in places if text[:m.start()].endswith(p)), key=len, default="")
        if place:
            claim(m.start() - len(place), m.end(), "no_data", "exclude")
    for pattern in words["asides"]["patterns"]:
        for m in re.finditer(pattern, text):
            claim(m.start(), m.end(), "neutral", "")


def prefer_patterns(text, hits, words, used):
    """整句的说法（「交给承运商以后几天到」）比里面的单个词（「交给承运商」）准，盖住的单个词不算。"""
    found = []
    aside = [(a, b) for a, b, kind, key in hits if kind == "neutral" and key != "word"]  # 只避开补充说明，「物流那边」这种词不碍事
    for metric_id, level, pattern in words["metric_patterns"]:
        for m in re.finditer(pattern, text):
            if any(m.start() < b and a < m.end() for a, b in aside):
                continue
            if not any(m.start() < b and a < m.end() for a, b, _, _ in found):
                found.append((m.start(), m.end(), f"metric_{level}", metric_id))
    for a, b, _, _ in found:
        for i in range(a, b):
            used[i] = True
    inside = lambda hit: any(a <= hit[0] and hit[1] <= b for a, b, _, _ in found)
    kept = [h for h in hits if not (h[2].startswith(("metric_", "vague_metric")) and inside(h))]
    return kept + found


def read_rank(text, words):
    """「最高、最慢、前五名」。返回 (方向, 几个)；方向是 high、low、good、bad 或 None。"""
    direction, position = None, len(text) + 1
    best = 0
    for name, phrases in words["rank"].items():
        for phrase in phrases:
            at = text.find(phrase)
            if at < 0 or not timewords.contains(text, [phrase]):
                continue
            if any(timewords.contains(text, [n]) and phrase in n for n in words["neutral"]):
                continue
            if at < position or (at == position and len(phrase) > best):
                direction, position, best = name, at, len(phrase)
    top = None
    for pattern, implied in TOP_PATTERNS:
        m = re.search(pattern, text)
        if m:
            if direction is None and implied is None:
                continue  # 「两个州比一比」不是排名
            token = m.group(1)
            top = int(token) if token.isdigit() else TOP_CN.get(token) or TOP_EN.get(token)
            direction = direction or implied
            break
    return direction, top


def joined(one, two, text):
    """两个说法之间没有逗号、「和」、and，就是在说一件事。
    「delivered orders」「签收订单」没带「多少、数」这些字时只是在说哪些订单，隔着逗号也算一件事。"""
    gap = text[min(one[1], two[1]):max(one[0], two[0])]
    adjective = one[2] == "delivered_orders" and not re.search(r"多少|几|数|量|number|count|how many|volume", text[one[0]:one[1]])
    apart = r"[和与及&+]|以及|(?<![a-z])and(?![a-z])" if adjective else r"[,，、;；?？和与及]|以及|(?<![a-z])and(?![a-z])"
    return not re.search(apart, gap)


def pick_metrics(hits, text, used):
    """从命中的说法里挑指标。返回 (指标列表, 是不是反着说的)。"""
    strong = [(a, b, key, kind == "metric_flipped") for a, b, kind, key in hits if kind in ("metric_strong", "metric_flipped")]
    count = [(a, b, key, False) for a, b, kind, key in hits if kind == "metric_count"]
    weak = [key for _, _, kind, key in hits if kind == "metric_weak"]
    combo = [key for _, _, kind, key in hits if kind == "combo"]
    # 「有多少单迟到」问的是迟到，「签收订单的平均天数」问的是天数：这两个让位，除非中间有逗号或「和」
    main = [s for s in strong if s[2] not in ("orders", "delivered_orders")]
    chosen = main + [s for s in strong + count if s not in main and not any(joined(s, m, text) for m in main)]
    chosen.sort()
    ids, flipped = [], False
    for _, _, key, flip in chosen:
        if key not in ids:
            ids.append(key)
        flipped = flipped or flip
    if not ids and combo:
        ids = [config.load()["words"]["combo"][combo[0]]["metric"]]
    if not ids and timewords.contains(text, config.load()["words"]["speed"]):
        ids = ["delivery_days"]  # 只说「最快、最慢」，没说别的，就是问送达天数
    if not ids and weak and not unread(text, used, config.load()["words"]):
        ids = [weak[0]]  # 只看到「订单」这种泛称：别的字都读懂了才敢当成订单数
    return ids[:3], flipped


def unread(text, used, words):
    """没读懂、也没用上的词。中文要连着两个字以上，英文要一个完整的词。"""
    found = []
    for m in re.finditer(r"[a-z]{3,}", text):
        if not any(used[m.start():m.end()]) and m.group(0) not in words["filler"]["en"]:
            found.append(m.group(0))
    rest = "".join("|" if used[i] or not "\u4e00" <= ch <= "\u9fff" else ch for i, ch in enumerate(text))
    for filler in words["filler"]["zh"]:  # 词典里已经按长短排好，长的先去掉
        rest = rest.replace(filler, "|")
    found += [piece for piece in rest.split("|") if len(piece) >= 2]
    return list(dict.fromkeys(found))


def parse_unread(question):
    """一个问题里没读懂的词（给 approaches.py 用）。"""
    cfg = config.load()
    text = read_text(question)
    _, used = scan(text, timewords.read(text, cfg["words"], cfg["data"])["spans"], cfg["words"])
    return unread(text, used, cfg["words"])


def two_steps(hits, text, words):
    """「订单最多的州，准时率是多少」：要先按一个数找出州，再看另一个数。这里一次只会做一步。"""
    m = re.search(words["two_steps"], text)
    if not m:
        return False
    metric = lambda ok: {key for a, b, kind, key in hits if kind.startswith("metric_") and ok(a, b)}
    middle = (m.start() + m.end()) / 2
    first, then = metric(lambda a, b: a < middle), metric(lambda a, b: a >= middle)
    if timewords.contains(m.group(0), words["speed"]):
        (first if CJK_ANY.search(m.group(0)) else then).add("delivery_days")
    return bool(first and then and not first & then)


def mixed_places(hits, text):
    """「圣保罗和南部」：州和大区放在一起。只有「东南部的圣保罗」这种套着说的才懂。"""
    region_of = {s["id"]: s["region"] for s in config.load()["states"]}
    states = [h for h in hits if h[2] == "state"]
    regions = [h for h in hits if h[2] == "region"]
    if not states or not regions:
        return False
    gap = lambda one, two: text[min(one[1], two[1]):max(one[0], two[0])]
    nested = any(region_of[s[3]] == r[3] and re.fullmatch(r" ?(?:的|地区的?|region|\(|, ?| in (?:the )?)? ?", gap(s, r)) for s in states for r in regions)
    return not (nested and all(region_of[s[3]] in {r[3] for r in regions} for s in states))


def order_for(direction, metric_id, flipped):
    """把「最高、最好、最快」变成从大到小或从小到大。"""
    better = config.metric(metric_id)["better"]
    if direction in ("good", "bad"):
        high_first = (direction == "good") == (better == "high")
    else:
        high_first = direction == "high"
        if flipped:
            high_first = not high_first
    return "high_first" if high_first else "low_first"


def parse(question):
    """把一个问题变成结构。"""
    cfg = config.load()
    words, data = cfg["words"], cfg["data"]
    text = read_text(question)
    time = timewords.read(text, words, data)
    hits, used = scan(text, time["spans"], words)
    of = lambda kind: [key for _, _, k, key in hits if k == kind]
    unique = lambda items: list(dict.fromkeys(items))

    if of("refuse"):
        return {"kind": "refuse", "topic": of("refuse")[0]}
    metrics, flipped = pick_metrics(hits, text, used)
    yields = {item["id"] for item in words["no_data"] if item.get("yields")}
    other = any(kind in ("metric_strong", "metric_flipped") and key != "orders" for _, _, kind, key in hits)
    absent = [topic for topic in of("no_data") if not (topic in yields and other)]
    if absent:
        return {"kind": "no_data", "topic": absent[0]}
    if two_steps(hits, text, words):
        return {"kind": "no_data", "topic": "two_steps"}
    if mixed_places(hits, text):
        return {"kind": "no_data", "topic": "mixed_places"}
    vague = unique(of("vague_metric"))
    direction, top = read_rank(text, words)
    if direction is None and of("combo"):
        direction = words["combo"][of("combo")[0]]["rank"]

    states, regions, categories = unique(of("state")), unique(of("region")), unique(of("category"))
    by = [d for d in unique(of("dim"))]
    periods = time["periods"]

    if timewords.contains(text, words["trend"]) and not any(d in by for d in ("day", "week", "month", "quarter", "year", "weekday")):
        short = len(periods) == 1 and periods[0][0][:7] == periods[0][1][:7]
        by.insert(0, "day" if short else "month")
    if direction and not by and not (len(states) > 1 or len(regions) > 1 or len(categories) > 1 or len(periods) > 1):
        for dim, bare in words["bare_dims"].items():
            if bare_after(text, used, bare):
                by = [dim]
                break
    together = timewords.contains(text, words["together"]) and not timewords.contains(text, words["separately"]) and not direction  # 「三个州加起来」要一个总数，不拆开
    for dim, values in (("state", states), ("region", regions), ("category", categories)):
        if len(values) > 1 and dim not in by and not together:
            by.append(dim)
    if len(periods) > 1:
        by = [d for d in by if d not in ("month", "quarter", "year", "day", "week")]
    by = by[:2]
    if periods and any(leftover(text, used, pattern) for pattern in words["time_leftover"]):
        periods, time = [], {**time, "problem": "half_read"}

    missing, options = [], {}
    if not metrics:
        missing.append("metric")
        options["metric"] = words["vague_metrics"][int(vague[0])]["options"] if vague else ["orders", "delivery_days", "on_time_rate", "freight_per_order"]
    if of("vague_place") and not states and not regions:
        missing.append("place")
        options["place"] = [r["id"] for r in cfg["regions"]]
    if direction and not by and len(periods) < 2:
        missing.append("dim")
        options["dim"] = ["state", "region", "category", "month"]
    if not periods:
        if time["problem"] == "outside":
            return {"kind": "no_data", "topic": "period", "asked": time["asked"]}
        by_time = any(d in by for d in ("day", "week", "month", "quarter", "year"))
        if time["problem"] == "none" and by_time:
            periods = [(data["first"], data["last"])]  # 「哪个月最多」没说范围，就看全部数据
        else:
            missing.append("time")
            options["time"] = time_options(time, data)

    order = order_for(direction, metrics[0], flipped) if direction and metrics else None
    if direction and top is None:
        top = 5 if re.search(r"哪些|哪几|which (?:states|regions|months|categories|product categories|product groups)|各|每个|排名|排行|rank", text) else 1
    intent = {
        "metrics": metrics, "by": by,
        "states": states, "regions": regions, "categories": categories,
        "periods": [list(p) for p in periods],
        "order": order if by or len(periods) > 1 else None,
        "top": top if direction and (by or len(periods) > 1) else None,
    }
    if missing:
        return {"kind": "ask", "missing": missing, "options": options, "why": time["problem"], "partial": intent}
    return {"kind": "answer", **intent, "unread": unread(text, used, words)}


def leftover(text, used, pattern):
    """还有没有没被认走的时间词，比如「中旬」「end of」。"""
    return any(not any(used[m.start():m.end()]) for m in re.finditer(pattern, text))


def bare_after(text, used, bare):
    """「最慢的州」：词典里没有「州」这种单字，排名时才认。"""
    for word in bare:
        at = text.find(word)
        while at >= 0:
            end = at + len(word)
            left = at == 0 or not (timewords.is_latin(word[0]) and timewords.is_latin(text[at - 1]))
            right = end == len(text) or not (timewords.is_latin(word[-1]) and timewords.is_latin(text[end]))
            if left and right and not any(used[at:end]):
                return True
            at = text.find(word, at + 1)
    return False


def time_options(time, data):
    """追问时间时给的选项，都是日期范围。"""
    if time["problem"] == "no_year" and time.get("month"):
        m = time["month"]
        import calendar
        out = []
        for y in (2017, 2018):
            p = [f"{y}-{m:02d}-01", f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"]
            if p[0] >= data["full_from"] and p[1] <= data["full_to"]:
                out.append(p)
        return out
    year = [["2017-01-01", "2017-12-31"], ["2018-01-01", "2018-12-31"]]
    return [["2018-08-01", "2018-08-31"], year[1], year[0], [data["first"], data["last"]]]

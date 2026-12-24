"""从问题里读出时间。只认写得清楚的时间；读不准就说明为什么，不猜。

返回值 read(text) 是一个字典：
  periods  读出来的时间段，[(开始日, 结束日)]，日期都是 YYYY-MM-DD
  problem  没读出来的原因：none（没提时间）、relative（上个月、最近……）、
           season（年底、旺季……）、no_year（只说了月份）、outside（数据里没有的年份）、
           half_read（读出了一部分，但还剩「中旬」这类没读懂的时间词，在 rules.py 里判断）
  month    只说了月份时，是几月（用来给出「2017 年还是 2018 年」的选项）
  spans    用掉的字的位置，后面认指标时跳过
"""
import calendar
import re

CN = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
EN_MONTH = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5,
            "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9,
            "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12}
EN_NUMBER = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
             "ten": 10, "eleven": 11, "first": 1, "second": 2, "third": 3, "fourth": 4, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4}
N = r"(\d{1,2}|[一二两三四五六七八九十]{1,3})"
EN_M = "(" + "|".join(sorted(EN_MONTH, key=len, reverse=True)) + ")"
EN_N = r"(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven)"
B, E = r"(?<![a-z0-9])", r"(?![a-z0-9])"

# 每条：名字、规则式。按顺序试，先匹配到的先占位
TOKENS = [
    ("season", B + r"(?:early|mid|late) (?:in )?(?:20\d\d)" + E),
    ("ymd", r"(?<!\d)(20\d\d)[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)"),
    ("ym", r"(?<!\d)(20\d\d)[-/.](\d{1,2})(?!\d)"),
    ("yq", r"(?<!\d)(20\d\d) ?q([1-4])" + E),
    ("qy", B + r"q([1-4]) ?(?:of )?(20\d\d)(?!\d)"),
    ("yh", r"(?<!\d)(20\d\d) ?h([12])" + E),
    ("hy", B + r"h([12]) ?(?:of )?(20\d\d)(?!\d)"),
    ("span_first", r"(?:前|头|开头|最初|开始的?)" + N + r"个月"),
    ("span_last", r"(?:后|最后|末尾|末)" + N + r"个月"),
    ("span_first_en", B + r"first " + EN_N + r" months" + E),
    ("span_last_en", B + r"(?:last|final) " + EN_N + r" months of(?= (?:the year )?20\d\d)"),
    ("quarter", r"第?([一二三四1-4])(?:个)?季度?"),
    ("quarter_en", B + r"(first|second|third|fourth|1st|2nd|3rd|4th) quarter" + E),
    ("quarter_q", B + r"q([1-4])" + E),
    ("half1", r"(?:上|前)半年"),
    ("half2", r"(?:下|后)半年"),
    ("half1_en", B + r"(?:first half|1st half|h1)" + E),
    ("half2_en", B + r"(?:second half|2nd half|last half|h2)" + E),
    ("month_list", r"(?<![\d.])(\d{1,2})(?=(?:(?:[、,和跟与到至~-]|以及)\d{1,2})+月)"),
    ("month_list_cn", r"([一二三四五六七八九十]{1,2})(?=(?:[、,和跟与到至~-][一二三四五六七八九十]{1,2})+月)"),
    ("month", r"(?<!\d)(\d{1,2})月份?"),
    ("month_cn", r"(?<![一二三四五六七八九十每])([一二三四五六七八九十]{1,2})月份?"),
    ("day_cn", r"(?<=月)(\d{1,2})[日号]"),
    ("md_en", B + EN_M + r" (\d{1,2})(?:st|nd|rd|th)?(?!\d)"),
    ("dm_en", r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)? (?:of )?" + EN_M + E),
    ("month_en", B + EN_M + E),
    ("year", r"(?<!\d)(20\d\d)(?:年度|年)?(?!\d)"),
    ("year_cn", r"二[零〇]一([六七八九])年?"),
    ("year_short", r"(?<!\d)(1[5-9])年"),
    ("year_short_cn", r"(?<![一二三四五六七八九十])一([六七八九])年"),
]
RANGE = re.compile(r"^(?:底|末)?[ ,]*(?:到|至|~|-|—|–|一直到|直到|through|thru|to|till|until|up to)(?: the end of| end of)?[ ]*$")
AND = re.compile(r"^[ ,]*and[ ]*$")
LINK = re.compile(r"^[ ,、]*(?:的|第|of|of the year|in|年|,|the)?[ ]*$")
FROM_ON = re.compile(r"^(?:以来|至今|到现在|到目前|开始|起| onwards?| to date| to now)")
AFTER = re.compile(r"^(?:以后|之后|过后)")
BEFORE = re.compile(r"^(?:以前|之前)")


def number(text):
    """把「12」「十二」「twelve」变成 12。"""
    if text.isdigit():
        return int(text)
    if text in EN_NUMBER:
        return EN_NUMBER[text]
    if text == "十":
        return 10
    if text.startswith("十"):
        return 10 + CN[text[1]]
    if len(text) == 2 and text.endswith("十"):
        return CN[text[0]] * 10
    if len(text) == 3 and text[1] == "十":
        return CN[text[0]] * 10 + CN[text[2]]
    return CN[text[0]] if len(text) == 1 else 0


def tokenise(text):
    """找出所有时间词，返回 [(开始, 结束, 名字, 各个括号里的内容)]，按位置排好。"""
    used, found = [False] * len(text), []
    for name, pattern in TOKENS:
        for hit in re.finditer(pattern, text):
            a, b = hit.start(), hit.end()
            if any(used[a:b]):
                continue
            if name in ("month_en", "md_en", "dm_en") and "may" in hit.groups() and not may_is_month(text, a, b):
                continue
            if name in ("month", "month_list", "month_cn", "month_list_cn") and not 1 <= number(hit.group(1)) <= 12:
                continue
            for i in range(a, b):
                used[i] = True
            found.append((a, b, name, hit.groups()))
    return sorted(found)


def may_is_month(text, a, b):
    """英文 may 也是「可能」。前后有日期的样子才当五月。"""
    before, after = text[:a], text[b:]
    return bool(re.search(r"(?:in|of|for|from|during|since|and|to|until|through|between|vs|versus|than|by|,) $", before)
                or re.match(r"(?:,? ?(?:20\d\d|and|to|through|until|vs|versus|or)(?![a-z])|'s|$|[?.!,])", after)
                or re.search(r"\d", text[a:b]))


def piece(name, g):
    """把一个时间词变成 {年, 月, 日, 季, 半年, 前几个月, 后几个月}。"""
    if name == "ymd":
        return {"y": int(g[0]), "m": int(g[1]), "d": int(g[2])}
    if name == "ym":
        return {"y": int(g[0]), "m": int(g[1])}
    if name == "yq":
        return {"y": int(g[0]), "q": int(g[1])}
    if name == "qy":
        return {"y": int(g[1]), "q": int(g[0])}
    if name == "yh":
        return {"y": int(g[0]), "h": int(g[1])}
    if name == "hy":
        return {"y": int(g[1]), "h": int(g[0])}
    if name in ("span_first", "span_first_en"):
        return {"first": number(g[0])}
    if name in ("span_last", "span_last_en"):
        return {"last": number(g[0])}
    if name in ("quarter", "quarter_en", "quarter_q"):
        return {"q": number(g[0])}
    if name in ("half1", "half1_en"):
        return {"h": 1}
    if name in ("half2", "half2_en"):
        return {"h": 2}
    if name in ("month_list", "month_list_cn", "month", "month_cn"):
        return {"m": number(g[0])}
    if name == "day_cn":
        return {"d": int(g[0])}
    if name == "md_en":
        return {"m": EN_MONTH[g[0]], "d": int(g[1])}
    if name == "dm_en":
        return {"m": EN_MONTH[g[1]], "d": int(g[0])}
    if name == "month_en":
        return {"m": EN_MONTH[g[0]]}
    if name == "year":
        return {"y": int(g[0])}
    if name == "year_cn":
        return {"y": 2010 + CN[g[0]]}
    if name == "year_short":
        return {"y": 2000 + int(g[0])}
    return {"y": 2010 + CN[g[0]]}  # year_short_cn


def atoms(text):
    """把挨着的时间词拼成一个：「2018 年」+「5 月」是一个时间。"""
    out = []
    for a, b, name, groups in tokenise(text):
        if name == "season":
            out.append({"a": a, "b": b, "season": True})
            continue
        part = piece(name, groups)
        if out and "season" not in out[-1]:
            last = out[-1]
            gap = text[last["b"]:a]
            clash = set(part) & set(last)
            year_after = set(part) == {"y"} and "y" not in last
            inside_year = "y" in last and "y" not in part and set(last) - {"a", "b"} == {"y"}
            day_after = set(part) == {"d"} and "m" in last
            if not clash and LINK.match(gap) and (year_after or inside_year or day_after):
                last.update(part)
                last["b"] = b
                continue
        out.append({"a": a, "b": b, **part})
    return out


def edges(atom):
    """一个完整的时间对应的第一天和最后一天。日期不对返回 None。"""
    y = atom["y"]
    first, last = 1, 12
    if "d" in atom:
        if not 1 <= atom["m"] <= 12 or not 1 <= atom["d"] <= calendar.monthrange(y, atom["m"])[1]:
            return None
        day = f"{y}-{atom['m']:02d}-{atom['d']:02d}"
        return day, day
    if "m" in atom:
        first = last = atom["m"]
    elif "q" in atom:
        first, last = atom["q"] * 3 - 2, atom["q"] * 3
    elif "h" in atom:
        first, last = (1, 6) if atom["h"] == 1 else (7, 12)
    elif "first" in atom:
        last = atom["first"]
    elif "last" in atom:
        first = 13 - atom["last"]
    if not (1 <= first <= last <= 12):
        return None
    return f"{y}-{first:02d}-01", f"{y}-{last:02d}-{calendar.monthrange(y, last)[1]:02d}"


def fill_years(found, text):
    """只说了月份的，跟着最近的年份走：先看前面，再看后面。"""
    lone = [x for x in found if set(x) - {"a", "b"} == {"y"}]
    bare = [x for x in found if "y" not in x]
    # 「2017 年和 2018 年 5 月」：前一个年份也指 5 月
    for x, nxt in zip(found, found[1:]):
        if x in lone and "y" in nxt and nxt not in lone and re.match(r"^[ ]*(?:和|与|跟|及|、|and|vs|versus|比|对比|or|还是)[ ]*$", text[x["b"]:nxt["a"]]):
            for key in ("m", "q", "h", "first", "last"):
                if key in nxt:
                    x[key] = nxt[key]
    lone = [x for x in found if set(x) - {"a", "b"} == {"y"}]
    if bare and len(lone) > 1:
        # 「5 月份 2017 年和 2018 年比」：每个年份都配上这个月
        shape = {k: v for k, v in bare[0].items() if k not in ("a", "b")}
        if len(bare) == 1:
            for x in lone:
                x.update(shape)
            return [x for x in found if x is not bare[0]]
    year = None
    for x in found:
        if "y" in x:
            year = x["y"]
        elif year:
            x["y"] = year
    year = None
    for x in reversed(found):
        if "y" in x:
            year = x["y"]
        elif year:
            x["y"] = year
    if bare:
        found = [x for x in found if x not in lone]
    return found


def shift_year(period, years):
    a, b = period
    move = lambda d: f"{int(d[:4]) + years}-{d[5:]}"
    start, end = move(a), move(b)
    if end[5:] in ("02-28", "02-29"):
        end = f"{end[:4]}-02-{calendar.monthrange(int(end[:4]), 2)[1]:02d}"
    return start, end


def previous_month(period):
    y, m = int(period[0][:4]), int(period[0][5:7])
    y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return f"{y}-{m:02d}-01", f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"


def is_month(period):
    y, m = int(period[0][:4]), int(period[0][5:7])
    return period[0].endswith("-01") and period[1] == f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"


def contains(text, phrases):
    """有没有出现过某个说法。英文要整词。"""
    for phrase in phrases:
        start = text.find(phrase)
        while start >= 0:
            end = start + len(phrase)
            left = start == 0 or not (is_latin(phrase[0]) and is_latin(text[start - 1]))
            right = end == len(text) or not (is_latin(phrase[-1]) and is_latin(text[end]))
            if left and right:
                return phrase
            start = text.find(phrase, start + 1)
    return None


def is_latin(ch):
    return ("a" <= ch <= "z") or ("0" <= ch <= "9")


def read(text, words, data):
    """text 是整理过的问题。words 是词典，data 是数据的起止日期。"""
    found = atoms(text)
    spans = [(x["a"], x["b"]) for x in found]
    result = {"periods": [], "problem": None, "month": None, "spans": spans}
    vague_season = any("season" in x for x in found) or contains(text, words["season_time"])
    found = [x for x in found if "season" not in x]
    relative = contains(text, words["relative_time"])
    if vague_season:
        result["problem"] = "season"
        return result
    if not found:
        if relative:
            result["problem"] = "relative"
        elif contains(text, words["all_time"]):
            result["periods"] = [(data["first"], data["last"])]
        else:
            result["problem"] = "none"
        return result
    found = fill_years(found, text)
    if any("y" not in x for x in found):
        result["problem"] = "no_year"
        lost = next(x for x in found if "y" not in x)
        result["month"] = lost.get("m")
        return result
    periods, i = [], 0
    while i < len(found):
        here = edges(found[i])
        if here is None:
            result["problem"] = "none"
            return result
        nxt = found[i + 1] if i + 1 < len(found) else None
        gap = text[found[i]["b"]:nxt["a"]] if nxt else ""
        between = nxt and AND.match(gap) and re.search(r"between (?:the )?$", text[:found[i]["a"]])
        if nxt and (RANGE.match(gap) or between):
            there = edges(nxt)
            if there is None or there[1] < here[0]:
                result["problem"] = "none"
                return result
            periods.append((here[0], there[1]))
            i += 2
            continue
        rest = text[found[i]["b"]:]
        head = text[:found[i]["a"]]
        if len(found) == 1 and (FROM_ON.match(rest) or re.search(r"(?<![a-z])since (?:the start of |the beginning of )?$", head)):
            periods.append((here[0], data["last"]))
        elif len(found) == 1 and (AFTER.match(rest) or re.search(r"(?<![a-z])after $", head)):
            periods.append((next_day(here[1]), data["last"]))
        elif len(found) == 1 and (BEFORE.match(rest) or re.search(r"(?<![a-z])before $", head)):
            periods.append((data["first"], day_before(here[0])))
        elif len(found) == 1 and re.search(r"(?:截至|截止到?|(?<![a-z])(?:until|up to|through) )$", head):
            periods.append((data["first"], here[1]))
        else:
            periods.append(here)
        i += 1
    unique = []
    for p in periods:
        if p not in unique:
            unique.append(p)
    if len(unique) == 1 and contains(text, words["yoy"]):
        unique.insert(0, shift_year(unique[0], -1))
    elif len(unique) == 1 and is_month(unique[0]) and contains(text, words["mom"]):
        unique.insert(0, previous_month(unique[0]))
    if all(b < data["first"] or a > data["last"] for a, b in unique):
        result["problem"] = "outside"
        result["asked"] = [list(p) for p in unique]
        return result
    result["periods"] = unique[:6]
    return result


def next_day(day):
    y, m, d = map(int, day.split("-"))
    if d < calendar.monthrange(y, m)[1]:
        return f"{y}-{m:02d}-{d + 1:02d}"
    return f"{y}-{m + 1:02d}-01" if m < 12 else f"{y + 1}-01-01"


def day_before(day):
    y, m, d = map(int, day.split("-"))
    if d > 1:
        return f"{y}-{m:02d}-{d - 1:02d}"
    y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"

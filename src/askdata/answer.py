"""执行查询，配上口径、数据范围、提醒和一句解读。解读里的数字全由这里算。"""
import calendar
import re

from . import config, sqlgen

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]


# ---------- 数字和名字怎么写 ----------

def fixed(x, digits):
    """四舍五入到几位小数，加千分位。网页里的 JavaScript 用同样的算法，保证两边一字不差。"""
    scale = 10 ** digits
    n = int(abs(x) * scale + 0.5 + 1e-9)
    whole, rest = divmod(n, scale)
    text = f"{whole:,}" + (f".{rest:0{digits}d}" if digits else "")
    return ("-" if x < 0 and n else "") + text


def show(value, metric, lang):
    """按指标的单位写一个数。"""
    if value is None:
        return "没有数" if lang == "zh" else "no value"
    unit, digits = metric["unit"], metric["digits"]
    if unit == "percent":
        return fixed(value * 100, digits) + "%"
    if unit == "days":
        return fixed(value, digits) + (" 天" if lang == "zh" else " days")
    if unit == "money":
        return fixed(value, digits) + " 雷亚尔" if lang == "zh" else "R$" + fixed(value, digits)
    return fixed(value, digits) + (" 单" if lang == "zh" else " orders")


def period_label(start, end, lang):
    data = config.load()["data"]
    y1, m1, d1 = map(int, start.split("-"))
    y2, m2, d2 = map(int, end.split("-"))
    zh = lang == "zh"
    if start == data["first"] and end == data["last"]:
        return f"全部数据（{start} 至 {end}）" if zh else f"all data ({start} to {end})"
    if start == end:
        return f"{y1} 年 {m1} 月 {d1} 日" if zh else f"{d1} {MONTHS[m1 - 1]} {y1}"
    if d1 == 1 and d2 == calendar.monthrange(y2, m2)[1]:
        if y1 == y2 and (m1, m2) == (1, 12):
            return f"{y1} 年" if zh else f"{y1}"
        if y1 == y2 and (m1, m2) in ((1, 6), (7, 12)):
            if zh:
                return f"{y1} 年{'上' if m1 == 1 else '下'}半年"
            return f"the {'first' if m1 == 1 else 'second'} half of {y1}"
        if y1 == y2 and m2 - m1 == 2 and m1 % 3 == 1:
            return f"{y1} 年第 {m2 // 3} 季度" if zh else f"Q{m2 // 3} {y1}"
        if y1 == y2 and m1 == m2:
            return f"{y1} 年 {m1} 月" if zh else f"{MONTHS[m1 - 1]} {y1}"
        if y1 == y2:
            return f"{y1} 年 {m1} 月至 {m2} 月" if zh else f"{MONTHS[m1 - 1]} to {MONTHS[m2 - 1]} {y1}"
        if zh:
            return f"{y1} 年 {m1} 月至 {y2} 年 {m2} 月"
        return f"{MONTHS[m1 - 1]} {y1} to {MONTHS[m2 - 1]} {y2}"
    return f"{start} 至 {end}" if zh else f"{start} to {end}"


def key_label(dim, key, lang):
    """把一行的分组值写成人看的名字。"""
    if key is None:
        return "没有记录" if lang == "zh" else "not recorded"
    if dim == "period":
        return period_label(*key.split("/"), lang)
    if dim == "month":
        y, m = map(int, key.split("-"))
        return f"{y} 年 {m} 月" if lang == "zh" else f"{MONTHS[m - 1]} {y}"
    if dim == "quarter":
        return f"{key[:4]} 年第 {key[6]} 季度" if lang == "zh" else f"Q{key[6]} {key[:4]}"
    if dim == "year":
        return f"{key} 年" if lang == "zh" else key
    if dim == "day":
        return period_label(key, key, lang)
    if dim == "week":
        return f"{key} 起的一周" if lang == "zh" else f"week of {key}"
    kind = {"weekday": "weekdays", "region": "regions", "state": "states", "category": "categories"}[dim]
    return config.names(kind)[key][lang]


def places(intent, lang):
    """筛选范围怎么说：「圣保罗州」「南部的家具」。没有筛选就是全国。"""
    names = [config.names(kind)[v][lang] for kind in ("states", "regions") for v in intent[kind]]
    groups = [config.names("categories")[v][lang] for v in intent["categories"]]
    mark = "、" if lang == "zh" else ", "
    where = mark.join(names) if names else ("全国" if lang == "zh" else "all of Brazil")
    if not groups:
        return where
    return f"{where}，{mark.join(groups)}" if lang == "zh" else f"{where}, {mark.join(groups)}"


# ---------- 查询 ----------

def fetch(con, intent):
    sql, columns = sqlgen.build(intent)
    rows = [list(r) for r in con.execute(sql).fetchall()]
    return sql, columns, rows


def base_column(metric):
    """这个指标是按多少个订单（或评价）算出来的。"""
    return metric["den"] if metric["den"] and metric["den"] != "goods_value" else None


def notes(intent, columns, rows, lang):
    """数据范围和样本太少的提醒。"""
    data, out = config.load()["data"], []
    if any(a < data["full_from"] for a, _ in intent["periods"]):
        out.append(f"2016 年的数据不全，只有 {data['early_orders']} 单，不能代表平时。" if lang == "zh"
                   else f"Data for 2016 is incomplete ({data['early_orders']} orders) and not representative.")
    if any(b > data["full_to"] for _, b in intent["periods"]):
        out.append(f"2018 年的数据只完整到 8 月，9 月以后只有 {data['late_orders']} 单。" if lang == "zh"
                   else f"Data for 2018 is complete only up to August; there are {data['late_orders']} orders after that.")
    if len(intent["periods"]) == 1 and not any(intent[k] for k in ("by", "states", "regions", "categories")):
        before = previous(*intent["periods"][0])
        if before and before[0] < data["full_from"] <= intent["periods"][0][0]:
            out.append(f"{period_label(*before, lang)}的数据不全，没有拿来比。" if lang == "zh"
                       else f"Data for {period_label(*before, lang)} is incomplete, so there is no comparison with it.")
    small = data["small_sample"]
    keys = columns[:columns.index(intent["metrics"][0])]
    for m in (config.metric(x) for x in intent["metrics"]):
        base = base_column(m)
        if not base or base not in columns:
            continue
        thin = [r for r in rows if (r[columns.index(base)] or 0) < small]
        if not thin:
            continue
        unit = ("条评价", "reviews") if base == "reviews" else ("单", "orders")
        count = lambda r: fixed(r[columns.index(base)] or 0, 0)
        if not keys:
            out.append(f"{m['zh']}：只有 {count(thin[0])} {unit[0]}，样本太少，数字不稳。" if lang == "zh"
                       else f"{m['en']}: only {count(thin[0])} {unit[1]}, too few for a stable figure.")
            continue
        name = lambda r: " ".join(key_label(k, r[i], lang) for i, k in enumerate(keys))
        listed = [f"{name(r)} {count(r)} {unit[0]}" if lang == "zh" else f"{name(r)} {count(r)} {unit[1]}" for r in thin[:3]]
        if lang == "zh":
            out.append(f"{m['zh']}：样本太少，数字不稳的有{spaced('、'.join(listed))}{f'，共 {len(thin)} 组' if len(thin) > 3 else ''}。")
        else:
            out.append(f"{m['en']}: too few cases for a stable figure: {', '.join(listed)}{f' ({len(thin)} groups in all)' if len(thin) > 3 else ''}.")
    return out


def full_buckets(dim, rows):
    """时间序列里，只拿数据完整的那几段来说高低。"""
    data = config.load()["data"]
    if dim == "month":
        return [r for r in rows if data["full_from"][:7] <= r[0] <= data["full_to"][:7]]
    if dim == "quarter":
        return [r for r in rows if "2017-Q1" <= r[0] <= "2018-Q2"]
    if dim == "year":
        return [r for r in rows if r[0] in ("2017", "2018")]
    if dim in ("day", "week"):
        return [r for r in rows if data["full_from"] <= r[0] <= data["full_to"]]
    return rows


def gap_text(new, old, metric, lang):
    """两个数差多少：比例说百分点，天数说天，别的说百分之几。"""
    unit, zh = metric["unit"], lang == "zh"
    diff = new - old
    if unit == "percent":
        digits = metric["digits"]
        size = fixed(abs(fixed_value(new * 100, digits) - fixed_value(old * 100, digits)), digits)
        if not size.strip("0.,"):
            return "一样" if zh else "the same"
        return f"{'高' if diff > 0 else '低'} {size} 个百分点" if zh else f"{size} percentage points {'higher' if diff > 0 else 'lower'}"
    if unit == "days":
        size = fixed(abs(fixed_value(new, 1) - fixed_value(old, 1)), 1)
        if not size.strip("0.,"):
            return "一样" if zh else "the same"
        return f"{'多' if diff > 0 else '少'} {size} 天" if zh else f"{size} days {'longer' if diff > 0 else 'shorter'}"
    if not old:
        return ""
    size = fixed(abs(diff) / old * 100, 1)
    if not size.strip("0.,"):
        return "基本一样" if zh else "about the same"
    more, less = ("高", "低") if metric["den"] else ("多", "少")
    return f"{more if diff > 0 else less} {size}%" if zh else f"{size}% {'higher' if diff > 0 else 'lower'}"


def fixed_value(x, digits):
    return float(fixed(x, digits).replace(",", ""))


def extreme(order, metric, lang):
    """最高、最低；天数说最长、最短；单数和金额说最多、最少。"""
    kind = "days" if metric["unit"] == "days" else "total" if metric["den"] is None else "rate"
    word = {"zh": {"days": ("最长", "最短"), "total": ("最多", "最少"), "rate": ("最高", "最低")},
            "en": {"days": ("longest", "shortest"), "total": ("highest", "lowest"), "rate": ("highest", "lowest")}}
    return word[lang][kind][0 if order == "high_first" else 1]


def spaced(text):
    """中文后面跟着数字时空一格。"""
    return " " + text if text[:1].isdigit() else text


def tight(text):
    """数字和百分号后面空一格再接中文，汉字后面不空。"""
    return text if "\u4e00" <= text[-1:] <= "\u9fff" else text + " "


def with_late(value, metric, lang):
    """准时率后面补一句晚到多少，免得人再去算。"""
    text = show(value, metric, lang)
    if metric["id"] == "on_time_rate" and value is not None:
        late = fixed(100 - fixed_value(value * 100, 1), 1)
        return f"{text}（{late}% 晚到）" if lang == "zh" else f"{text} ({late}% late)"
    return text


def with_count(row, columns, metric, lang):
    """一个比例，后面写上是多少单，免得人再去算。准时率写晚到了多少。"""
    value, base = row[columns.index(metric["id"])], base_column(metric)
    if metric["unit"] != "percent" or not base or value is None:
        return show(value, metric, lang)
    part, whole = row[columns.index(metric["num"])], row[columns.index(base)]
    unit = ("条", "reviews") if base == "reviews" else ("单", "orders")
    late = metric["id"] == "on_time_rate"
    text, n = with_late(value, metric, lang), fixed(whole - part if late else part, 0)
    if late:
        return f"{text[:-1]}，共 {n} 单）" if lang == "zh" else f"{text[:-1]}, {n} orders)"
    return f"{text}（{n} {unit[0]}）" if lang == "zh" else f"{text} ({n} {unit[1]})"


def reference(con, intent):
    """对照：同一段时间全国的数；本来就问全国时，用上一段一样长的时间。只给比率和平均数用。"""
    data = config.load()["data"]
    if len(intent["periods"]) != 1:
        return None
    wide = {**intent, "states": [], "regions": [], "categories": [], "by": [], "order": None, "top": None}
    if intent["states"] or intent["regions"] or intent["categories"] or intent["by"]:
        sql, columns, rows = fetch(con, wide)
        return {"kind": "nation", "sql": sql, "row": rows[0], "columns": columns, "period": intent["periods"][0]}
    a, b = intent["periods"][0]
    before = previous(a, b)
    if before is None or before[0] < data["full_from"] or b > data["full_to"]:
        return None
    sql, columns, rows = fetch(con, {**wide, "periods": [before]})
    return {"kind": "before", "sql": sql, "row": rows[0], "columns": columns, "period": before}


def previous(a, b):
    """上一段一样长的时间。只认整月、整季、半年、整年。"""
    y1, m1, d1 = map(int, a.split("-"))
    y2, m2, d2 = map(int, b.split("-"))
    if d1 != 1 or d2 != calendar.monthrange(y2, m2)[1]:
        return None
    months = (y2 - y1) * 12 + m2 - m1 + 1
    if months not in (1, 3, 6, 12) or (m1 - 1) % months:
        return None
    start = y1 * 12 + m1 - 1 - months
    end = start + months - 1
    ys, ms, ye, me = start // 12, start % 12 + 1, end // 12, end % 12 + 1
    return [f"{ys}-{ms:02d}-01", f"{ye}-{me:02d}-{calendar.monthrange(ye, me)[1]:02d}"]


def lead_scope(intent, keys, lang):
    """句子开头的范围。按州比较时，州名后面会列出来，开头就不重复。"""
    rest = dict(intent)
    if "state" in keys:
        rest["states"] = []
    if "region" in keys:
        rest["regions"] = []
    if "category" in keys:
        rest["categories"] = []
    narrowed = rest["states"] or rest["regions"] or rest["categories"]
    return places(rest, lang) if narrowed or not keys or keys == ["period"] else ""


def facts(con, intent, columns, rows, ref, lang):
    """一条一条的事实，每条都是现成的句子。解读只能用这里出现过的数字。"""
    zh, out = lang == "zh", []
    keys = columns[:columns.index(intent["metrics"][0])]
    scope = lead_scope(intent, keys, lang)
    when = "、".join(period_label(a, b, lang) for a, b in intent["periods"]) if zh else \
        " and ".join(period_label(a, b, lang) for a, b in intent["periods"])
    for m in (config.metric(x) for x in intent["metrics"]):
        at = columns.index(m["id"])
        name = m[lang]
        if zh:
            lead = f"{when}，{scope}的{name}" if scope else f"{when}，{name}"
        else:
            lead = f"{name}, {scope}, {when}" if scope else f"{name}, {when}"
        ratio = m["den"] is not None
        if not keys:
            value = rows[0][at]
            text = f"{lead}是 {with_count(rows[0], columns, m, lang)}" if zh else f"{lead}: {with_count(rows[0], columns, m, lang)}"
            base = base_column(m)
            if base:
                n = fixed(rows[0][columns.index(base)] or 0, 0)
                what = {"reviews": ("条评价", "reviews")}.get(base, ("单", "orders"))
                text += f"，按 {n} {what[0]}算" if zh else f", based on {n} {what[1]}"
            out.append(text)
            if ref and value is not None:
                old = ref["row"][ref["columns"].index(m["id"])]
                if old is not None and ref["kind"] == "before":
                    label = period_label(*ref["period"], lang)
                    out.append(f"{label}是 {show(old, m, lang)}，这次{gap_text(value, old, m, lang)}" if zh
                               else f"{label}: {show(old, m, lang)}; this period is {gap_text(value, old, m, lang)}")
                elif old is not None and ratio:
                    out.append(f"同期全国是 {show(old, m, lang)}，这里{gap_text(value, old, m, lang)}" if zh
                               else f"all of Brazil in the same period: {show(old, m, lang)}; this one is {gap_text(value, old, m, lang)}")
                elif old:
                    share = fixed(value / old * 100, 1)
                    out.append(f"占同期全国的 {share}%" if zh else f"{share}% of all of Brazil in the same period")
            continue
        if keys == ["period"]:
            label = lambda r: key_label("period", r[0], lang)
            listed = [f"{label(r)}是 {show(r[at], m, lang)}" if zh else f"{label(r)}: {show(r[at], m, lang)}" for r in rows]
            out.append((f"{scope}的{name}：" if zh else f"{name}, {scope}: ") + ("；" if zh else "; ").join(listed))
            if len(rows) == 2 and rows[0][at] is not None and rows[1][at] is not None:
                gap = gap_text(rows[1][at], rows[0][at], m, lang)
                out.append(f"后一段比前一段{gap}" if zh else f"the later period is {gap}")
            continue
        if len(keys) > 1:
            # 两层分组：时间线太多说不清，改说整段时间里各组的高低
            group = next((k for k in keys if k not in ("period",) + sqlgen.TIME_DIMS), None)
            if group is None:
                continue
            if len(intent["periods"]) > 1:
                # 几段时间、几个地方一起比：一段时间说一句
                for period in intent["periods"]:
                    _, sub_columns, here = fetch(con, {**intent, "metrics": [m["id"]], "by": [group], "periods": [period], "order": "high_first", "top": 50})
                    label, where = period_label(*period, lang), f"{scope}的{name}" if zh and scope else name
                    start = f"{label}，{where}" if zh else f"{name}, {scope + ', ' if scope else ''}{label}"
                    out += high_low(start, here, group, sub_columns.index(m["id"]), m, lang)
                continue
            _, sub_columns, here = fetch(con, {**intent, "metrics": [m["id"]], "by": [group], "order": "high_first", "top": 50})
            sub_at, dim = sub_columns.index(m["id"]), group
        else:
            here, sub_at, dim = rows, at, keys[0]
        have = [r for r in here if r[sub_at] is not None]
        if not have:
            continue
        if dim in ("day", "week", "month", "quarter", "year"):
            have = full_buckets(dim, have) or have
        say = lambda r: f"{key_label(dim, r[0], lang)}（{show(r[sub_at], m, lang)}）" if zh else f"{key_label(dim, r[0], lang)} ({show(r[sub_at], m, lang)})"
        if intent["order"] and len(keys) == 1:
            word = extreme(intent["order"], m, lang)
            named = have[:intent["top"]]
            if len(named) == 1:
                text = f"{lead}{word}的是{spaced(say(named[0]))}" if zh else f"{lead}: {word} is {say(named[0])}"
                if len(have) > 1:
                    text += f"，其次是{spaced(say(have[1]))}" if zh else f", followed by {say(have[1])}"
            else:
                text = f"{lead}{word}的依次是" + spaced("、".join(say(r) for r in named)) if zh \
                    else f"{lead}, {word} first: " + ", ".join(say(r) for r in named)
            out.append(text)
        else:
            out += high_low(lead, have, dim, sub_at, m, lang)
            if len(have) > 1 and dim in ("month", "quarter", "year"):
                a, b = have[0], have[-1]
                out.append(f"从{spaced(key_label(dim, a[0], lang))}到{spaced(key_label(dim, b[0], lang))}，由 {tight(show(a[sub_at], m, lang))}变成 {show(b[sub_at], m, lang)}" if zh
                           else f"from {key_label(dim, a[0], lang)} to {key_label(dim, b[0], lang)} it went from {show(a[sub_at], m, lang)} to {show(b[sub_at], m, lang)}")
        if ref and ratio and ref["kind"] == "nation":
            old = ref["row"][ref["columns"].index(m["id"])]
            if old is not None:
                out.append(f"同期全国平均是 {show(old, m, lang)}" if zh else f"all of Brazil in the same period: {show(old, m, lang)}")
    return out


def high_low(lead, rows, dim, at, metric, lang):
    """一组数里最高的和最低的，写成一句。"""
    zh, have = lang == "zh", sorted((r for r in rows if r[at] is not None), key=lambda r: r[at])
    if not have:
        return []
    say = lambda r: f"{key_label(dim, r[0], lang)}（{show(r[at], metric, lang)}）" if zh else f"{key_label(dim, r[0], lang)} ({show(r[at], metric, lang)})"
    if len(have) == 1:
        return [f"{lead}：{say(have[0])}" if zh else f"{lead}: {say(have[0])}"]
    top, low = extreme("high_first", metric, lang), extreme("low_first", metric, lang)
    return [f"{lead}{top}的是{spaced(say(have[-1]))}，{low}的是{spaced(say(have[0]))}" if zh
            else f"{lead}: {top} is {say(have[-1])}, {low} is {say(have[0])}"]


def sentence(fact_list, lang):
    """不用大模型时的解读：把事实连成一句。"""
    if not fact_list:
        return "结果见下面的表。" if lang == "zh" else "The result is in the table below."
    if lang == "zh":
        return "；".join(fact_list[:3]) + "。"
    text = "; ".join(fact_list[:3]) + "."
    return text[0].upper() + text[1:]


def respond(con, intent, lang):
    """完整的回答。"""
    intent = sqlgen.check(intent)
    sql, columns, rows = fetch(con, intent)
    first = columns.index(intent["metrics"][0])
    if not rows or all(v is None for r in rows for v in r[first:first + len(intent["metrics"])]):
        return {"kind": "no_data", "topic": "empty", "intent": intent, "sql": sql}
    ref = reference(con, intent)
    listed = facts(con, intent, columns, rows, ref, lang)
    return {
        "kind": "answer", "intent": intent, "sql": sql, "columns": columns, "rows": rows,
        "reference_sql": ref["sql"] if ref else None,
        "scope": places(intent, lang),
        "period": [period_label(a, b, lang) for a, b in intent["periods"]],
        "definitions": [{"id": m["id"], "name": m[lang], "text": m[f"def_{lang}"], "formula": m[f"formula_{lang}"],
                         "owner": m["owner"]} for m in (config.metric(x) for x in intent["metrics"])],
        "notes": notes(intent, columns, rows, lang),
        "facts": listed, "sentence": sentence(listed, lang),
    }


# ---------- 核对解读里的数字 ----------

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers_in(text):
    """句子里出现的所有数字，去掉千分位。"""
    return [n.replace(",", "").rstrip(".") for n in NUMBER.findall(text)]


def unsupported_numbers(text, fact_list):
    """解读里有、事实里没有的数字。空的才算通过。"""
    allowed = {float(n) for n in numbers_in(" ".join(fact_list))}
    return [n for n in numbers_in(text) if float(n) not in allowed]

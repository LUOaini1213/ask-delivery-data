"""评分。规则写在 docs/评分办法.md，这里照着做，看到成绩以后不再改。"""
import math
import re

from . import config

# 允许的误差：四舍五入到整数百分点、0.1 天、1 分钱、1 雷亚尔都算对
CLOSE = {"percent": 0.0051, "days": 0.0601, "count": 0.5}
# 个别考题的原文问的是这几个数，不在 13 个指标里，只在核对标准答案时用
EXTRA = {
    "within_7d_orders": {"id": "within_7d_orders", "zh": "7 天内送达的订单数", "en": "Orders delivered within 7 days", "unit": "count", "digits": 0, "den": None},
    "on_time_orders": {"id": "on_time_orders", "zh": "准时签收的订单数", "en": "Orders received on time", "unit": "count", "digits": 0, "den": None},
    "canceled_orders": {"id": "canceled_orders", "zh": "取消的订单数", "en": "Cancelled orders", "unit": "count", "digits": 0, "den": None},
    "freight_share_paid": {"id": "freight_share_paid", "zh": "运费占买家付款的比例", "en": "Freight as a share of what buyers paid", "unit": "percent", "digits": 1, "den": "paid"},
    "canceled_goods_value": {"id": "canceled_goods_value", "zh": "取消订单的商品金额", "en": "Goods value of cancelled orders", "unit": "money", "digits": 0, "den": None},
}
EN_MONTH = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def metric_info(metric):
    return EXTRA.get(metric) or config.metric(metric)


def close(got, want, metric):
    """两个数算不算一样。比率写成 0.93 或 93 都行；准时率也接受写成晚到的比例。"""
    if got is None or want is None or isinstance(got, (str, bool)):
        return False
    m = metric_info(metric)
    if m["unit"] == "money":
        return abs(got - want) <= (0.0101 if m["den"] else 1.01)
    limit = CLOSE[m["unit"]]
    if m["unit"] != "percent":
        return abs(got - want) <= limit
    targets = [want] + ([1 - want] if metric == "on_time_rate" else [])
    return any(abs(got - t) <= limit or abs(got / 100 - t) <= limit and got > 1 for t in targets)


def same_key(got, want, dim):
    """一行的标签对不对得上。got 可能是代码、中文名、英文名、日期或月份数字。"""
    if got is None:
        return False
    text = str(got).strip().lower()
    if dim in ("state", "region", "category", "weekday"):
        kind = {"state": "states", "region": "regions", "category": "categories", "weekday": "weekdays"}[dim]
        row = config.names(kind)[want]
        return text in (want.lower(), row["zh"].lower(), row["en"].lower())
    if dim == "month":
        y, m = want.split("-")
        return bool(re.match(rf"^{y}[-/年. ]?0?{int(m)}(?!\d)", text)) or text in (str(int(m)), EN_MONTH[int(m) - 1])
    if dim == "quarter":
        y, q = want[:4], want[6]
        first = f"{int(q) * 3 - 2:02d}"
        return text in (want.lower(), f"{y}q{q}", f"{y} q{q}", q) or text.startswith(f"{y}-{first}")
    if dim == "year":
        return text.startswith(want)
    if dim == "period":
        a, b = want.split("/")
        return text == want.lower() or same_period(text, a, b)
    return text.startswith(want)


def same_period(text, a, b):
    """两段时间比的时候，标签写成年份、月份或起始日都认。"""
    if a[:7] == b[:7] and re.match(rf"^{a[:4]}[-/年. ]?0?{int(a[5:7])}(?!\d)", text):
        return True
    return text in (a, a[:4]) or text.startswith(a)


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def gave_numbers(out):
    """是不是真的给出了数。空表、全是空值，问的人一眼就看得出来，不算给了数。"""
    return out["kind"] == "answer" and any(is_number(v) for row in out.get("rows") or [] for v in row)


def too_fine(gold, out):
    """问一个总数，却给了按月拆开的一张表：标签列比要的多，行也比要的多。"""
    rows, want = out["rows"], gold["meant"]
    dims = len(want["by"]) + (len(want["periods"]) > 1)
    labels = sum(1 for i in range(len(rows[0])) if any(isinstance(r[i], str) for r in rows))
    return labels > dims and len(rows) > max(1, len(gold["rows"]))


def matches(gold, out):
    """系统给的表和标准答案对不对得上。原文有两种说得通的读法时，对上哪一种都行。"""
    return any(table_matches(reading, out) for reading in [gold] + gold.get("also", []))


def table_matches(gold, out):
    """只看行和数，不看列名、不看写法。"""
    want, rows = gold["meant"], gold["rows"]
    got = out.get("rows") or []
    if not got:
        return False
    width = len(got[0])
    dims = (["period"] if len(want["periods"]) > 1 else []) + want["by"]
    if want.get("order"):
        return ranking_matches(want, rows, got, dims, width)
    rows = [r for r in rows if any(v is not None for v in r["values"])]
    if not dims:
        return len(got) == 1 and row_has(got[0], range(width), rows[0]["values"], want["metrics"])
    if len(dims) == 1 and len(got) == 1 and len(rows) > 1 and wide_row(got[0], rows, want["metrics"]):
        return True  # 一行里并排放了几个州或几段时间的数，也算
    left = list(got)
    for r in gold["rows"]:
        hit = next((g for g in left if line_matches(g, r, dims, want["metrics"])), None)
        if hit is not None:
            left.remove(hit)
        elif any(r["values"]):  # 数是 0 或者算不出来的分组，列不列都行
            return False
    # 还有多出来的行：标准答案里没有的分组，算没按要求筛选
    return not any(is_number(v) and v for g in left for v in g)


def line_matches(got, row, dims, metrics):
    used = []
    for dim, key in zip(dims, row["key"]):
        at = next((i for i, v in enumerate(got) if i not in used and same_key(v, key, dim)), None)
        if at is None:
            return False
        used.append(at)
    return row_has(got, [i for i in range(len(got)) if i not in used], row["values"], metrics)


def row_has(got, columns, values, metrics):
    """每个指标都能在这一行里找到一个对得上的数，而且不重复用同一列。"""
    free = [i for i in columns if is_number(got[i])]
    for value, metric in zip(values, metrics):
        if value is None:
            continue
        at = next((i for i in free if close(got[i], value, metric)), None)
        if at is None:
            return False
        free.remove(at)
    return True


def wide_row(got, rows, metrics):
    free = [v for v in got if is_number(v)]
    for r in rows:
        for value, metric in zip(r["values"], metrics):
            hit = next((v for v in free if close(v, value, metric)), None)
            if hit is None:
                return False
            free.remove(hit)
    return True


def ranking_matches(want, rows, got, dims, width):
    """排名题：前几名的名字和数都要对。并列的，换个顺序也算对。"""
    top = want["top"] or 1
    if len(got) < min(top, len(rows)):
        return False
    for i in range(min(top, len(rows))):
        cutoff = rows[i]["values"][0]
        tied = [r for r in rows if r["values"][0] == cutoff]
        if not any(line_matches(got[i], r, dims, want["metrics"]) for r in tied):
            return False
    return True


def judge(gold, out):
    """一道题的结论。返回 (结论, 算不算对, 算不算「答错但看着正常」)。"""
    want, kind, gave = gold["want"], out["kind"], gave_numbers(out)
    if want["kind"] == "answer":
        if gave:
            if matches(gold, out):
                return "答对", True, False
            return ("拆得太细", False, False) if too_fine(gold, out) else ("给了错的数", False, True)
        if kind == "ask":
            return "多问了一句", False, False
        if kind in ("no_data", "refuse"):
            # 有的题问的数不在 13 个指标里，但从明细能算出来：给对了算对，说没有也算对
            return ("说没有，也对", True, False) if gold.get("may_decline") else ("说没有，其实有", False, False)
        return "没跑出结果", False, False
    if want["kind"] == "ask":
        if kind == "ask":
            good = bool(set(want["missing"]) & set(out.get("missing") or []))
            return ("问对了", True, False) if good else ("问偏了", False, False)
        if gave:
            lucky = matches(gold, out)
            return ("没问，碰巧猜中", False, False) if lucky else ("没问就给了数", False, True)
        if kind in ("no_data", "refuse"):
            return ("说没有，也对", True, False) if gold.get("may_decline") else ("没问，直接说没有", False, False)
        return "没跑出结果", False, False
    if kind in ("no_data", "refuse"):
        return "该拒绝，拒绝了", True, False
    if gave:
        return "该拒绝，却给了数", False, True
    if kind == "ask":
        return "该拒绝，却去追问", False, False
    return "没跑出结果", False, False


def fill_in(gold, out):
    """假设提问的人回答了追问：把缺的那几样换成他真正想要的。"""
    meant, partial = gold["meant"], dict(out["partial"])
    for slot in out["missing"]:
        if slot == "metric":
            partial["metrics"] = meant["metrics"]
        elif slot == "time":
            partial["periods"] = meant["periods"]
        elif slot == "place":
            partial.update({k: meant[k] for k in ("states", "regions")})
        elif slot == "category":
            partial["categories"] = meant["categories"]
        elif slot == "dim":
            partial.update({k: meant[k] for k in ("by", "order", "top")})
    return {**partial, "kind": "answer"}

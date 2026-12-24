"""把结构拼成 SQL。只有名单里的指标、分组和筛选能进来，大模型写的字一个都不会进 SQL。"""
import datetime
import re

from . import config

DIM_SQL = {
    "day": "strftime(order_date, '%Y-%m-%d')",
    "week": "strftime(date_trunc('week', order_date), '%Y-%m-%d')",
    "month": "strftime(order_date, '%Y-%m')",
    "quarter": "strftime(order_date, '%Y') || '-Q' || quarter(order_date)",
    "year": "strftime(order_date, '%Y')",
    "weekday": "CAST(isodow(order_date) AS VARCHAR)",
    "region": "region",
    "state": "state",
    "category": "category",
}
TIME_DIMS = ("day", "week", "month", "quarter", "year", "weekday")
ROUNDED = ("goods_value", "freight", "delivery_days_sum", "handling_days_sum", "transit_days_sum")
MAX_ROWS = 700


class BadIntent(ValueError):
    """结构里有名单以外的东西。"""


def real_date(text):
    """是不是 2018-02-28 这种写法，而且真有这一天。"""
    try:
        return re.fullmatch(r"\d{4}-\d{2}-\d{2}", text) is not None and bool(datetime.date.fromisoformat(text))
    except (TypeError, ValueError):
        return False


def check(intent):
    """逐项核对名单。返回一份干净的结构，不合格就报错。"""
    metrics = config.names("metrics")
    clean = {"kind": "answer"}
    clean["metrics"] = list(dict.fromkeys(intent.get("metrics") or []))
    if not 1 <= len(clean["metrics"]) <= 3 or any(m not in metrics for m in clean["metrics"]):
        raise BadIntent("指标不在名单里")
    clean["by"] = list(dict.fromkeys(intent.get("by") or []))
    if len(clean["by"]) > 2 or any(d not in DIM_SQL for d in clean["by"]):
        raise BadIntent("分组不在名单里")
    for key in ("states", "regions", "categories"):
        allowed = config.names(key)
        clean[key] = list(dict.fromkeys(intent.get(key) or []))
        if any(v not in allowed for v in clean[key]):
            raise BadIntent(f"{key} 里有名单以外的值")
    clean["periods"] = []
    for period in intent.get("periods") or []:
        start, end = period
        if not real_date(start) or not real_date(end) or start > end:
            raise BadIntent("日期写法不对")
        clean["periods"].append([start, end])
    if not 1 <= len(clean["periods"]) <= 6:
        raise BadIntent("没有时间段")
    if len(clean["periods"]) > 1:
        clean["by"] = [d for d in clean["by"] if d not in ("day", "week", "month", "quarter", "year")]
    clean["order"] = intent.get("order") if intent.get("order") in ("high_first", "low_first") else None
    top = intent.get("top")
    clean["top"] = int(top) if clean["order"] and isinstance(top, int) and 1 <= top <= 50 else None
    if not clean["by"] and len(clean["periods"]) == 1:
        clean["order"] = clean["top"] = None
    return clean


def quoted(values):
    return ", ".join(f"'{v}'" for v in values)


def total(column):
    """一列的合计。钱和天数按两位小数存，加起来再收一次尾。"""
    return f"round(sum({column}), 2)" if column in ROUNDED else f"sum({column})"


def parts(metric):
    return [metric["num"]] + ([metric["den"]] if metric["den"] else [])


def limit(intent):
    """问「哪个最高」也列前 5 个，方便比较；没问排名就全列。"""
    return max(intent["top"], 5) if intent["top"] else MAX_ROWS


def build(intent):
    """返回 (SQL, 列名列表)。列的顺序：分组、各个指标、用到的分子和分母。"""
    intent = check(intent)
    metrics = [config.metric(m) for m in intent["metrics"]]
    several = len(intent["periods"]) > 1
    select, keys = [], []
    if several:
        select.append("p.period")
        keys.append("period")
    for dim in intent["by"]:
        select.append(f"{DIM_SQL[dim]} AS {dim}" if DIM_SQL[dim] != dim else dim)
        keys.append(dim)
    for m in metrics:
        if m["den"]:
            select.append(f"sum({m['num']}) * 1.0 / nullif(sum({m['den']}), 0) AS {m['id']}")
        else:
            select.append(f"{total(m['num'])} AS {m['id']}")
    ids = [m["id"] for m in metrics]
    used = []
    for m in metrics:
        for column in parts(m):
            if m["den"] and column not in used and column not in ids:
                used.append(column)
                select.append(f"{total(column)} AS {column}")
    source, where = "daily", []
    if several:
        rows = ",\n              ".join(f"('{a}/{b}', DATE '{a}', DATE '{b}')" for a, b in intent["periods"])
        source += f"\nJOIN (VALUES {rows}) AS p(period, first_day, last_day)\n  ON order_date BETWEEN p.first_day AND p.last_day"
    else:
        a, b = intent["periods"][0]
        where.append(f"order_date BETWEEN DATE '{a}' AND DATE '{b}'")
    if intent["states"]:
        where.append(f"state IN ({quoted(intent['states'])})")
    if intent["regions"]:
        where.append(f"region IN ({quoted(intent['regions'])})")
    if intent["categories"]:
        where.append(f"category IN ({quoted(intent['categories'])})")
    sql = "SELECT " + ",\n       ".join(select) + f"\nFROM {source}"
    if where:
        sql += "\nWHERE " + "\n  AND ".join(where)
    if keys:
        sql += "\nGROUP BY " + ", ".join(str(i + 1) for i in range(len(keys)))
        if intent["order"]:
            direction = "DESC" if intent["order"] == "high_first" else "ASC"
            sql += f"\nORDER BY {ids[0]} {direction} NULLS LAST, " + ", ".join(keys)
        elif keys[0] in TIME_DIMS or keys[0] == "period":
            sql += "\nORDER BY " + ", ".join(keys)
        else:
            sql += f"\nORDER BY {ids[0]} DESC NULLS LAST, " + ", ".join(keys)
        sql += f"\nLIMIT {limit(intent)}"
    return sql, keys + ids + used

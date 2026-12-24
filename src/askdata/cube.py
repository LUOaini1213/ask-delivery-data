"""把日汇总压成一小包，放进网页。网页里的 cube.js 负责解开。

格式：4 个字节是说明的长度，接着是说明（JSON），后面一列一列放整数。
每个整数用变长编码：小的数占一个字节。金额和天数乘 100 存成整数，和数仓里的两位小数完全一样。
"""
import datetime
import gzip
import json
import struct

from . import config
from .mart import DAILY_COLUMNS

COUNTS = [c for c, t in DAILY_COLUMNS.items() if t == "BIGINT"]
CENTS = [c for c, t in DAILY_COLUMNS.items() if t == "DOUBLE"]


def varint(values):
    out = bytearray()
    for v in values:
        v = int(v)
        if v < 0:
            raise ValueError("只能存非负整数")
        while v >= 128:
            out.append((v & 127) | 128)
            v >>= 7
        out.append(v)
    return bytes(out)


def pack(con):
    """con 是有 daily 表的连接。返回压缩后的字节。"""
    cfg = config.load()
    states = [s["id"] for s in cfg["states"]]
    regions = [r["id"] for r in cfg["regions"]]
    categories = [c["id"] for c in cfg["categories"]]
    region_of = {s["id"]: s["region"] for s in cfg["states"]}
    columns = COUNTS + CENTS
    rows = con.execute(f"SELECT order_date, state, category, {', '.join(columns)} FROM daily "
                       "ORDER BY order_date, state, category").fetchall()
    first = rows[0][0]
    days = [(r[0] - first).days for r in rows]
    header = {"rows": len(rows), "first": str(first), "states": states, "regions": regions,
              "region_of_state": [regions.index(region_of[s]) for s in states], "categories": categories,
              "columns": columns, "cents": CENTS}
    head = json.dumps(header, separators=(",", ":")).encode()
    body = [varint(b - a for a, b in zip([0] + days, days)),
            varint(states.index(r[1]) for r in rows), varint(categories.index(r[2]) for r in rows)]
    for i, name in enumerate(columns):
        scale = 100 if name in CENTS else 1
        body.append(varint(round(r[3 + i] * scale) for r in rows))
    return gzip.compress(struct.pack("<I", len(head)) + head + b"".join(body), 9, mtime=0)


def day_number(text, first):
    return (datetime.date.fromisoformat(text) - datetime.date.fromisoformat(first)).days

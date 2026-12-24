"""给每道题算标准答案。用 independent.py（pandas 读原始文件）算，不碰数仓和系统的代码。

    python scripts/make_gold.py dev|dev2|test|test2|free

标准的「该怎么答」来自 eval/<名字>_labels.json：每道题都是读过问题原文以后定的，改了题卡的写明原因。
"""
import json
import sys

import _path  # noqa: F401
import independent
import pandas as pd

ROOT = independent.ROOT


def expected(orders, want):
    """按结构算出标准答案：[{key: [...], values: [...]}]。"""
    part = orders
    if want["states"]:
        part = part[part["state"].isin(want["states"])]
    if want["regions"]:
        part = part[part["region"].isin(want["regions"])]
    if want["categories"]:
        part = part[part["category"].isin(want["categories"])]
    rows = []
    several = len(want["periods"]) > 1
    for start, end in want["periods"]:
        inside = part[(part["date"] >= pd.Timestamp(start)) & (part["date"] <= pd.Timestamp(end))]
        prefix = [f"{start}/{end}"] if several else []
        if want["by"]:
            labels = [independent.bucket(inside, d).rename(f"k{i}") for i, d in enumerate(want["by"])]
            for key, group in inside.groupby(labels):
                key = list(key) if isinstance(key, tuple) else [key]
                rows.append({"key": prefix + key, "values": [independent.value(group, m) for m in want["metrics"]]})
        else:
            rows.append({"key": prefix, "values": [independent.value(inside, m) for m in want["metrics"]]})
    if want.get("order"):
        rows = [r for r in rows if r["values"][0] is not None]
        rows.sort(key=lambda r: r["values"][0], reverse=want["order"] == "high_first")
    return rows


def main(name):
    labels = json.loads((ROOT / "eval" / f"{name}_labels.json").read_text(encoding="utf-8"))
    orders = independent.load()
    gold = []
    for item in labels:
        row = {"id": item["id"], "want": item["want"]}
        target = item["want"] if item["want"]["kind"] == "answer" else item.get("hidden")
        if target:
            row["rows"] = expected(orders, target)
            row["meant"] = target
        if item.get("also"):  # 原文还有别的读法也说得通，也算对
            row["also"] = [{"meant": other, "rows": expected(orders, other)} for other in item["also"]]
        if item.get("difference"):  # 问「多了多少」，直接给两段时间的差也算对
            before, after = (r["values"][0] for r in row["rows"])
            row.setdefault("also", []).append({"meant": {**target, "periods": target["periods"][-1:]}, "rows": [{"key": [], "values": [after - before]}]})
        if item.get("may_decline"):
            row["may_decline"] = True
        gold.append(row)
    target = ROOT / "eval" / f"{name}_gold.json"
    target.write_text("[\n" + ",\n".join(json.dumps(g, ensure_ascii=False) for g in gold) + "\n]\n", encoding="utf-8", newline="\n")
    print(target, len(gold))


if __name__ == "__main__":
    main(sys.argv[1])

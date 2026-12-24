"""第 2 步：用独立代码把数仓里的每个指标重算一遍，逐个比对。"""
import json

import _path  # noqa: F401
import independent
from askdata import mart
from askdata.paths import CONFIG, RESULTS

SPLITS = [[], ["year"], ["quarter"], ["month"], ["week"], ["weekday"], ["region"], ["state"], ["category"],
          ["month", "region"], ["month", "state"], ["month", "category"], ["state", "category"]]
SQL_DIM = {
    "year": "strftime(order_date, '%Y')",
    "quarter": "strftime(order_date, '%Y') || '-Q' || quarter(order_date)",
    "month": "strftime(order_date, '%Y-%m')",
    "week": "strftime(date_trunc('week', order_date), '%Y-%m-%d')",
    "weekday": "CAST(isodow(order_date) AS VARCHAR)",
    "region": "region", "state": "state", "category": "category",
}
# 天数按两位小数存进汇总表，所以允许差 0.01 天；其余的数只允许浮点误差
TOLERANCE = {"delivery_days": 0.0101, "handling_days": 0.0101, "transit_days": 0.0101,
             "goods_value": 0.01, "freight_total": 0.01}


def compare(con, orders, metrics):
    checks, empty, wrong = 0, 0, []  # empty：两边都说算不出来（没有分母），不当成核对过的数
    worst = {m["id"]: 0.0 for m in metrics}
    for split in SPLITS:
        keys = [SQL_DIM[d] for d in split]
        columns = [f"{k} AS k{i}" for i, k in enumerate(keys)]
        for m in metrics:
            den = f"nullif(sum({m['den']}), 0)" if m["den"] else "1"
            columns.append(f"sum({m['num']}) * 1.0 / {den} AS {m['id']}")
        sql = f"SELECT {', '.join(columns)} FROM daily"
        if keys:
            sql += f" GROUP BY {', '.join(str(i + 1) for i in range(len(keys)))}"
        ours = {tuple(row[:len(split)]): row[len(split):] for row in con.execute(sql).fetchall()}
        if split:
            labels = [independent.bucket(orders, d).rename(f"k{i}") for i, d in enumerate(split)]
            groups = {(k if isinstance(k, tuple) else (k,)): g for k, g in orders.groupby(labels)}
        else:
            groups = {(): orders}
        if set(ours) != set(groups):
            wrong.append({"split": split, "problem": "分组不一样"})
            continue
        for key, part in groups.items():
            for m, ours_value in zip(metrics, ours[key]):
                theirs = independent.value(part, m["id"])
                if theirs is None and ours_value is None:
                    empty += 1
                    continue
                checks += 1
                if theirs is None or ours_value is None:
                    wrong.append({"split": split, "key": key, "metric": m["id"], "ours": ours_value, "theirs": theirs})
                    continue
                gap = abs(float(ours_value) - theirs)
                worst[m["id"]] = max(worst[m["id"]], gap)
                if gap > TOLERANCE.get(m["id"], 1e-9):
                    wrong.append({"split": split, "key": key, "metric": m["id"],
                                  "ours": float(ours_value), "theirs": theirs})
    return checks, wrong, worst, empty


def main():
    metrics = json.loads((CONFIG / "metrics.json").read_text(encoding="utf-8"))
    con = mart.open_daily()
    orders = independent.load()
    checks, wrong, worst, empty = compare(con, orders, metrics)
    totals = {m["id"]: independent.value(orders, m["id"]) for m in metrics}
    out = {"splits": ["+".join(s) or "全部" for s in SPLITS], "checks": checks, "both_empty": empty, "wrong": len(wrong),
           "first_wrong": wrong[:5], "largest_gap": worst, "totals": totals}
    (RESULTS / "metric_check.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if wrong:
        raise SystemExit("数仓和独立代码对不上")


if __name__ == "__main__":
    main()

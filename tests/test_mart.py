"""数仓算得对不对：用虚构的小数据，和另一段独立的 pandas 代码逐项比。"""
import json
import random

import check_metrics
import independent
import make_gold
import pytest
from conftest import ROOT

from askdata import answer, config, mart, sqlgen

FIXTURE = ROOT / "tests" / "fixture"


@pytest.fixture(scope="module")
def con():
    return mart.build(FIXTURE, ":memory:")


@pytest.fixture(scope="module")
def orders():
    return independent.load(FIXTURE)


def test_every_metric_matches_independent_code(con, orders):
    checks, wrong, _, _ = check_metrics.compare(con, orders, config.load()["metrics"])
    assert checks > 3000
    assert wrong == []


def test_published_daily_file_matches_the_recorded_totals():
    """仓里那份日汇总，加起来要等于从原始文件独立算出来、记在 results 里的数。"""
    recorded = json.loads((ROOT / "results" / "metric_check.json").read_text(encoding="utf-8"))
    assert recorded["wrong"] == 0
    con = mart.open_daily()
    for m in config.load()["metrics"]:
        den = f"nullif(sum({m['den']}), 0)" if m["den"] else "1"
        ours = con.execute(f"SELECT sum({m['num']}) * 1.0 / {den} FROM daily").fetchone()[0]
        assert abs(ours - recorded["totals"][m["id"]]) <= 0.02, m["id"]


def test_data_dates_in_config_match_the_file():
    data, con = config.load()["data"], mart.open_daily()
    first, last = con.execute("SELECT min(order_date), max(order_date) FROM daily").fetchone()
    assert (str(first), str(last)) == (data["first"], data["last"])
    count = lambda where: con.execute(f"SELECT sum(orders) FROM daily WHERE {where}").fetchone()[0]
    assert count(f"order_date < DATE '{data['full_from']}'") == data["early_orders"]
    assert count(f"order_date > DATE '{data['full_to']}'") == data["late_orders"]


def test_random_requests_match_independent_code(con, orders):
    """随机搭 150 个查询，程序拼的 SQL 和 pandas 逐行比。"""
    rng, cfg = random.Random(9), config.load()
    dims = ["month", "quarter", "year", "week", "weekday", "region", "state", "category"]
    for _ in range(150):
        want = {"kind": "answer", "metrics": rng.sample([m["id"] for m in cfg["metrics"]], rng.randint(1, 3)),
                "by": rng.sample(dims, rng.randint(0, 2)),
                "states": rng.choice([[], [], ["SP"], ["SP", "RJ"]]), "regions": rng.choice([[], [], ["southeast"]]),
                "categories": rng.choice([[], [], ["home"], ["beauty", "auto"]]),
                "periods": rng.choice([[["2017-01-01", "2018-08-31"]], [["2017-03-01", "2017-05-31"]], [["2018-03-05", "2018-03-05"]],
                                       [["2017-05-01", "2017-05-31"], ["2018-05-01", "2018-05-31"]]]), "order": None, "top": None}
        clean = sqlgen.check(want)
        _, columns, rows = answer.fetch(con, clean)
        keys = columns.index(clean["metrics"][0])
        ours = {tuple(r[:keys]): r[keys:keys + len(clean["metrics"])] for r in rows}
        theirs = {tuple(r["key"]): r["values"] for r in make_gold.expected(orders, clean)}
        if keys:
            theirs = {k: v for k, v in theirs.items() if k in ours or any(x for x in v)}
        assert set(ours) == set(theirs), want
        for key, values in ours.items():
            for metric, a, b in zip(clean["metrics"], values, theirs[key]):
                b = None if b == 0 and a is None else b
                assert (a is None and b is None) or abs(float(a) - b) <= 0.011, (want, key, metric, a, b)

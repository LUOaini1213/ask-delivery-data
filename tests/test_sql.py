"""拼 SQL：名单以外的东西进不来，算出来的数和独立代码一样。"""
import random

import independent
import make_gold
import pytest
from conftest import ROOT

from askdata import answer, approaches, config, mart, sqlgen

GOOD = {"metrics": ["orders"], "by": [], "states": [], "regions": [], "categories": [], "periods": [["2018-01-01", "2018-01-31"]],
        "order": None, "top": None}


@pytest.mark.parametrize("change", [
    {"metrics": ["orders; DROP TABLE daily"]}, {"metrics": []}, {"metrics": ["profit"]}, {"by": ["customer_unique_id"]},
    {"states": ["SP') OR 1=1 --"]}, {"regions": ["asia"]}, {"categories": ["guns"]}, {"periods": []},
    {"periods": [["2018-01-01' OR '1'='1", "2018-01-31"]]}, {"periods": [["2018-02-01", "2018-02-30"]]},
    {"periods": [["2018-02-01", "2018-01-01"]]}, {"by": ["day", "state", "region"]},
])
def test_anything_outside_the_lists_is_rejected(change):
    with pytest.raises(sqlgen.BadIntent):
        sqlgen.build({**GOOD, **change})


def test_sql_only_reads_the_daily_summary():
    sql, _ = sqlgen.build({**GOOD, "by": ["state", "month"], "order": "high_first", "top": 3})
    assert "FROM daily" in sql and "fact_orders" not in sql
    assert sql.count("SELECT") == 1 and ";" not in sql


def test_ranking_shows_a_few_more_rows_but_never_fewer_than_asked():
    assert "LIMIT 5" in sqlgen.build({**GOOD, "by": ["state"], "order": "high_first", "top": 1})[0]
    assert "LIMIT 7" in sqlgen.build({**GOOD, "by": ["state"], "order": "high_first", "top": 7})[0]


def test_overlapping_periods_each_get_their_own_full_count():
    con = mart.open_daily()
    both = {**GOOD, "periods": [["2018-01-01", "2018-06-30"], ["2018-05-01", "2018-05-31"]]}
    _, _, rows = answer.fetch(con, sqlgen.check(both))
    counts = {r[0]: r[1] for r in rows}
    assert counts["2018-05-01/2018-05-31"] == 6873
    assert counts["2018-01-01/2018-06-30"] == 41187


def test_random_requests_match_independent_code():
    """随机搭 150 个查询，程序拼的 SQL 和 pandas 逐行比。"""
    fixture = ROOT / "tests" / "fixture"
    con, orders = mart.build(fixture, ":memory:"), independent.load(fixture)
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


def test_the_open_database_cannot_be_written_or_escaped(tmp_path):
    path = tmp_path / "w.duckdb"
    mart.build(ROOT / "tests" / "fixture", path).close()
    con = approaches.open_warehouse(path)
    assert approaches.run_sql("SELECT count(*) AS n FROM fact_orders", con)["rows"] == [[411]]
    for bad in ("DELETE FROM fact_orders", "DROP TABLE fact_orders", "SELECT 1; SELECT 2", "UPDATE fact_orders SET freight = 0",
                "SELECT * FROM read_csv('data/raw_manifest.json')", "SELECT * FROM '/etc/passwd'"):
        assert approaches.run_sql(bad, con)["kind"] == "error", bad
    assert approaches.run_sql("SELECT count(*) AS n FROM fact_orders", con)["rows"] == [[411]]


def test_small_slips_in_model_sql_are_tidied():
    assert approaches.tidy("SELECT 1 FROM fact_orders WHERE order_date <= '2018-02-29'}") == "SELECT 1 FROM fact_orders WHERE order_date <= '2018-02-28'"

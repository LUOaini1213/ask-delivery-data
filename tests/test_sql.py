"""拼 SQL：名单以外的东西进不来，算出来的数和独立代码一样。"""
import pytest
import run_eval
from conftest import ROOT

from askdata import answer, approaches, mart, sqlgen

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


def test_every_filter_reaches_the_query():
    con = mart.open_daily()
    total = lambda **more: answer.fetch(con, sqlgen.check({**GOOD, "periods": [["2017-01-01", "2018-08-31"]], **more}))[2][0][0]
    whole = total()
    parts = sum(total(regions=[r]) for r in ("north", "northeast", "centerwest", "southeast", "south"))
    assert parts == whole == 99092
    assert total(states=["SP"]) == 41621 and total(regions=["south"], states=["SP"]) in (None, 0)
    assert 0 < total(categories=["furniture"]) < total(categories=["furniture", "home"]) < whole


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


def test_dumped_order_rows_are_hidden_before_they_are_saved():
    """直接写 SQL 有时会把整行订单倒出来。存盘以前，编号和文字都要隐去，只留第一行。"""
    order, buyer = "0" * 31 + "a", "b" * 32
    out = run_eval.hide_records({"kind": "answer", "rows": [[order, buyer, "campinas", 42.5], [buyer, order, "santos", 1.0]]})
    assert out["rows"] == [["（已隐去）", "（已隐去）", "（已隐去）", 42.5]]
    assert out["single_records"] and out["row_count"] == 2
    plain = {"kind": "answer", "rows": [["SP", 0.95]]}
    assert run_eval.hide_records(plain) == plain

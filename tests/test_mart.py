"""数仓算得对不对：用虚构的小数据，和另一段独立的 pandas 代码逐项比。"""
import json

import check_metrics
import independent
import pytest
from conftest import ROOT

from askdata import config, mart

FIXTURE = ROOT / "tests" / "fixture"


@pytest.fixture(scope="module")
def con():
    return mart.build(FIXTURE, ":memory:")


@pytest.fixture(scope="module")
def orders():
    return independent.load(FIXTURE)


def test_every_metric_matches_independent_code(con, orders):
    checks, wrong, _ = check_metrics.compare(con, orders, config.load()["metrics"])
    assert checks > 3000
    assert wrong == []


def one(con, order, column):
    return con.execute(f"SELECT {column} FROM fact_orders WHERE order_id = 'fake-order-{order:04d}'").fetchone()[0]


@pytest.mark.parametrize("order, column, want", [
    (501, "is_on_time", 1), (502, "is_on_time", 0),  # 承诺当天深夜算准时，过了零点算晚到
    (503, "is_within_7d", 1), (504, "is_within_7d", 0),  # 刚好 168 小时算 7 天内，多一秒不算
    (505, "handling_days", None), (506, "transit_days", None),  # 先后记反的不算
    (507, "is_delivered", 0), (507, "delivery_days", None), (508, "handling_days", None),
    (508, "review_count", 3), (508, "bad_review_count", 2), (509, "is_delivered", 0), (509, "is_canceled", 1),
    (510, "category", "beauty"), (510, "item_count", 2),
])
def test_tricky_orders(con, order, column, want):
    assert one(con, order, column) == want


def test_daily_has_no_single_order_or_person(con):
    columns = {r[0] for r in con.execute("DESCRIBE daily").fetchall()}
    assert columns == set(mart.DAILY_COLUMNS)
    assert not columns & {"order_id", "customer_unique_id", "customer_city", "seller_id"}


def test_daily_adds_up_to_the_orders(con):
    assert con.execute("SELECT sum(orders) FROM daily").fetchone()[0] == con.execute("SELECT count(*) FROM fact_orders").fetchone()[0] == 411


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

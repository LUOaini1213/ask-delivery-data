"""容易算错的单个订单，一条一条看。只用 DuckDB。"""
import pytest
from conftest import ROOT

from askdata import mart


@pytest.fixture(scope="module")
def con():
    return mart.build(ROOT / "tests" / "fixture", ":memory:")


def one(con, order, column):
    return con.execute(f"SELECT {column} FROM fact_orders WHERE order_id = 'fake-order-{order:04d}'").fetchone()[0]


@pytest.mark.parametrize("order, column, want", [
    (501, "is_on_time", 1), (502, "is_on_time", 0),  # 承诺当天深夜算准时，过了零点算晚到
    (503, "is_within_7d", 1), (504, "is_within_7d", 0),  # 刚好 168 小时算 7 天内，多一秒不算
    (505, "handling_days", None), (506, "transit_days", None),  # 先后记反的不算
    (507, "is_delivered", 0), (507, "delivery_days", None), (508, "handling_days", None),
    (508, "review_count", 3), (508, "bad_review_count", 2), (504, "bad_review_count", 0), (509, "is_delivered", 0), (509, "is_canceled", 1),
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

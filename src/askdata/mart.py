"""建小数仓：原始文件，到明细表（一单一行），再到日汇总表。"""
import duckdb

from .paths import CONFIG, DAILY_FILE, RAW, ROOT, WAREHOUSE

STEPS = ["01_load", "02_dims", "03_fact_orders", "04_daily"]
DAILY_COLUMNS = {
    "order_date": "DATE", "state": "VARCHAR", "region": "VARCHAR", "category": "VARCHAR",
    "orders": "BIGINT", "canceled_orders": "BIGINT", "priced_orders": "BIGINT",
    "goods_value": "DOUBLE", "freight": "DOUBLE",
    "delivered_orders": "BIGINT", "delivery_days_sum": "DOUBLE",
    "on_time_orders": "BIGINT", "within_7d_orders": "BIGINT",
    "handling_orders": "BIGINT", "handling_days_sum": "DOUBLE",
    "transit_orders": "BIGINT", "transit_days_sum": "DOUBLE",
    "reviews": "BIGINT", "bad_reviews": "BIGINT",
}


def connect(path=":memory:", read_only=False):
    con = duckdb.connect(str(path), read_only=read_only)
    con.execute("SET threads = 2")
    con.execute("SET memory_limit = '900MB'")
    return con


def build(raw=RAW, target=WAREHOUSE):
    """从原始文件建库，返回一个可写的连接。target 可以是 ':memory:'。"""
    con = connect(target)
    for name in STEPS:
        text = (ROOT / "sql" / f"{name}.sql").read_text(encoding="utf-8")
        text = text.replace("{raw}", str(raw).replace("\\", "/")).replace("{config}", str(CONFIG).replace("\\", "/"))
        con.execute(text)
    for name in ["raw_orders", "raw_items", "raw_customers", "raw_sellers", "raw_products", "raw_reviews"]:
        con.execute(f"DROP TABLE {name}")
    return con


def export_daily(con, target=DAILY_FILE):
    """把日汇总写成压缩的 CSV。进仓的只有这份汇总，没有订单号、买家编号和卖家编号。"""
    out = str(target).replace("\\", "/")
    con.execute(f"COPY (SELECT * FROM daily ORDER BY order_date, state, category) TO '{out}' (HEADER, COMPRESSION gzip)")


def open_daily(source=DAILY_FILE):
    """只用日汇总文件建一个内存库。没有原始数据也能查数。"""
    con = connect()
    columns = ", ".join(f"'{k}': '{v}'" for k, v in DAILY_COLUMNS.items())
    path = str(source).replace("\\", "/")
    con.execute(f"CREATE TABLE daily AS SELECT * FROM read_csv('{path}', header = true, columns = {{{columns}}})")
    return con

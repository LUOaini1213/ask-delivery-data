"""第 1 步：建数仓，导出日汇总，记下数据概况。"""
import json

import _path  # noqa: F401
from askdata import mart
from askdata.paths import DAILY_FILE, RAW, RESULTS, WAREHOUSE


def main():
    if WAREHOUSE.exists():
        WAREHOUSE.unlink()
    con = mart.build()
    mart.export_daily(con)
    one = lambda sql: con.execute(sql).fetchone()
    first, last = one("SELECT min(order_date), max(order_date) FROM daily")
    monthly = con.execute(
        "SELECT strftime(order_date, '%Y-%m') AS month, sum(orders), sum(delivered_orders) "
        "FROM daily GROUP BY 1 ORDER BY 1").fetchall()
    summary = {
        "orders": one("SELECT count(*) FROM fact_orders")[0],
        "daily_rows": one("SELECT count(*) FROM daily")[0],
        "daily_file_bytes": DAILY_FILE.stat().st_size,
        "first_order_date": str(first),
        "last_order_date": str(last),
        "orders_by_month": {m: int(n) for m, n, _ in monthly},
        "delivered_by_month": {m: int(d) for m, _, d in monthly},
        "states": one("SELECT count(DISTINCT state) FROM daily")[0],
        "categories": one("SELECT count(DISTINCT category) FROM daily")[0],
        "delivered_without_date": one(
            "SELECT count(*) FROM fact_orders WHERE order_status = 'delivered' AND is_delivered = 0")[0],
        "handling_skipped": one(
            "SELECT count(*) FROM fact_orders WHERE is_delivered = 1 AND handling_days IS NULL")[0],
        "transit_skipped": one(
            "SELECT count(*) FROM fact_orders WHERE is_delivered = 1 AND transit_days IS NULL")[0],
        "orders_without_items": one("SELECT count(*) FROM fact_orders WHERE item_count = 0")[0],
        "orders_with_two_or_more_reviews": one("SELECT count(*) FROM fact_orders WHERE review_count > 1")[0],
    }
    # 口径的影响：承诺时间存的是当天零点，直接比时刻会多算出多少迟到
    raw_orders = str(RAW / "olist_orders_dataset.csv").replace("\\", "/")
    by_clock = one(f"SELECT count(*) FILTER (order_delivered_customer_date <= order_estimated_delivery_date) "
                   f"FROM read_csv('{raw_orders}', header = true, sample_size = -1) "
                   "WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL")[0]
    by_date, delivered = one("SELECT sum(on_time_orders), sum(delivered_orders) FROM daily")
    summary["on_time_by_date"] = round(by_date / delivered, 6)
    summary["on_time_if_compared_by_clock"] = round(by_clock / delivered, 6)
    summary["orders_wrongly_late_by_clock"] = int(by_date - by_clock)
    con.close()
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "data_summary.json").write_text(
        json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
